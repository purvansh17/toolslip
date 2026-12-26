"""Connects a model to the tester. A model's start() returns a chat, and the
chat's next(results) returns the model's next Turn."""

import json
import re

from .run import Call, Turn


# US dollars per million tokens: new input, input saved to the cache, input read from it, output.
PRICES = {"claude-opus-5-6": (4, 5, 0.20, 20), "claude-sonnet-5-6": (2, 2.5, 0.10, 10),
          "claude-haiku-5-5": (0.10, 0.125, 0.01, 0.50)}


class OverBudget(Exception):
    pass


class Claude:
    """Claude through the official SDK."""

    def __init__(self, model="claude-opus-5-6", effort="medium", budget=5.0):
        import anthropic
        if model not in PRICES:
            raise ValueError(f"Add {model} to PRICES first, so the spending limit works.")
        self.budget, self.spent = budget, 0.0
        self.client, self.model, self.effort = anthropic.Anthropic(), model, effort
        self.name = f"{model} ({effort} effort)"

    def charge(self, usage):
        new, save, read, out = PRICES[self.model]
        self.spent += (usage.input_tokens * new + (usage.cache_creation_input_tokens or 0) * save
                       + (usage.cache_read_input_tokens or 0) * read + usage.output_tokens * out) / 1e6

    def start(self, system, prompt, tools):
        return ClaudeChat(self, system, prompt, tools)


class ClaudeChat:
    def __init__(self, model, system, prompt, tools):
        self.m, self.system, self.tools = model, system, tools
        self.messages = [{"role": "user", "content": prompt}]

    def next(self, results):
        if results:
            self.messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": c.id, "content": body, "is_error": error}
                for c, body, error in results]})
        if self.m.spent >= self.m.budget:
            raise OverBudget(f"Stopped at the ${self.m.budget:.2f} limit.")
        # No fallback model on purpose: another model's calls would spoil the score.
        reply = self.m.client.messages.create(
            model=self.m.model, max_tokens=16000, system=self.system, tools=self.tools,
            output_config={"effort": self.m.effort}, cache_control={"type": "ephemeral"},
            messages=self.messages)
        self.m.charge(reply.usage)
        self.messages.append({"role": "assistant", "content": reply.content})
        text = "\n".join(b.text for b in reply.content if b.type == "text")
        if reply.stop_reason == "tool_use":
            return Turn(text, [Call(b.id, b.name, b.input) for b in reply.content if b.type == "tool_use"])
        stops = {"end_turn": "end", "max_tokens": "length", "refusal": "refusal"}
        return Turn(text, stop=stops.get(reply.stop_reason, str(reply.stop_reason)))


CALL = re.compile(r"<tool_call>(.*?)(?:</tool_call>|\Z)", re.DOTALL)


def parse_calls(output: str) -> Turn:
    """Read calls in the <tool_call> format used by Qwen and similar models."""
    calls = []
    for n, raw in enumerate(CALL.findall(output)):
        raw = raw.strip()
        try:
            data = json.loads(raw)
            name, args = data["name"], data["arguments"]
            if not isinstance(name, str) or not isinstance(args, dict):
                raise ValueError
            calls.append(Call(str(n), name, args, raw))
        except (ValueError, KeyError, TypeError):
            calls.append(Call(str(n), "", None, raw))
    return Turn(CALL.sub("", output).strip(), calls)


def fix_template(template: str) -> str:
    """Some copies of Qwen2.5 carry an early typo that tells the model to write calls in
    double braces, which isn't valid JSON. Qwen has since corrected it, so do the same here."""
    return template.replace('{{\\"name\\": <function-name>, \\"arguments\\": <args-json-object>}}',
                            '{\\"name\\": <function-name>, \\"arguments\\": <args-json-object>}')


class Local:
    """A Hugging Face model on an Apple silicon Mac, through MLX. Picks the likeliest
    word each time, so a rerun gives the same result."""

    def __init__(self, model="Qwen/Qwen2.5-0.5B-Instruct", max_tokens=512):
        from mlx_lm import load
        self.name, self.max_tokens = model, max_tokens
        self.model, self.tokenizer = load(model)
        self.tokenizer.chat_template = fix_template(self.tokenizer.chat_template)

    def start(self, system, prompt, tools):
        return LocalChat(self, system, prompt, tools)


class LocalChat:
    def __init__(self, model, system, prompt, tools):
        self.m = model
        self.tools = [{"type": "function", "function": {
            "name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
            for t in tools]
        self.messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]

    def next(self, results):
        from mlx_lm import stream_generate
        for _, body, _ in results or []:
            self.messages.append({"role": "tool", "content": body})
        prompt = self.m.tokenizer.apply_chat_template(
            self.messages, tools=self.tools, add_generation_prompt=True)
        output, finish = "", None
        for part in stream_generate(self.m.model, self.m.tokenizer, prompt, max_tokens=self.m.max_tokens):
            output, finish = output + part.text, part.finish_reason
        self.messages.append({"role": "assistant", "content": output})
        turn = parse_calls(output)
        if finish == "length" and not turn.calls:
            turn.stop = "length"
        return turn
