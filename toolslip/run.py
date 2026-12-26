"""Runs one task with one model and records every slip."""

import json
import re
from dataclasses import dataclass, field

from jsonschema import Draft202012Validator

from .services import TOOLS, ToolError, fresh_state
from .tasks import Task

SYSTEM = (
    "You are an assistant that handles requests using the tools provided. "
    "Look up any ID you don't have. If a request is unclear or no tool can do it, "
    "change nothing and say what you need. When finished, reply with a short answer."
)
MAX_TURNS = 10
KIND_OF = {"cus": "customer", "ord": "order", "itm": "item", "per": "person", "evt": "event",
           "room": "room", "unit": "unit", "tkt": "ticket", "tech": "technician"}

# What can go wrong, in plain words.
SLIPS = {
    "malformed_call": "wrote a call that can't be read",
    "unknown_tool": "called a tool that doesn't exist",
    "bad_input": "left out an input or gave one of the wrong type",
    "invented_id": "used an ID it had never been shown",
    "not_an_id": "put a name or other words where an ID belongs",
    "mixed_up_id": "used a real ID of the wrong kind, such as an order ID for a customer",
    "rejected": "made a valid call that the service refused",
    "wrong_tool": "tried to change something with a tool the task doesn't need",
}


@dataclass
class Call:
    id: str
    name: str
    args: dict | None  # None when the call couldn't be read
    raw: str = ""


@dataclass
class Turn:
    text: str
    calls: list[Call] = field(default_factory=list)
    stop: str = "end"  # "end", or why the reply was cut short: "length", "refusal"


def toolset(task: Task, full: bool):
    """Only the task's service, or every service at once."""
    return [t for t in TOOLS.values() if full or t.service == task.service]


def seen(value: str, shown: str) -> bool:
    return re.search(rf"(?<![\w]){re.escape(value)}(?![\w])", shown) is not None


def ids_in(tool, args):
    for name, spec in tool.schema["properties"].items():
        if "x-id" in spec and name in args:
            for value in args[name] if isinstance(args[name], list) else [args[name]]:
                yield spec["x-id"], value


def execute(state, tools, call: Call, shown: str, wanted: set):
    """Run one call. Returns (result, slips). A bad call never reaches the service."""
    if call.args is None:
        return {"error": "The call was not valid JSON with a name and arguments."}, ["malformed_call"]
    tool = tools.get(call.name)
    if tool is None:
        return {"error": "There is no tool with that name."}, ["unknown_tool"]
    problems = list(Draft202012Validator(tool.schema).iter_errors(call.args))
    if problems:
        # Name the field, not the value, so the message can't make an invented ID look real.
        where = sorted({".".join(map(str, p.path)) or p.validator for p in problems})
        return {"error": f"Invalid input ({', '.join(where)}). Check the tool's schema."}, ["bad_input"]
    slips = []
    ids = list(ids_in(tool, call.args))
    if any(not seen(i, shown) for _, i in ids):
        slips.append("invented_id")
    for kind, i in ids:
        real = KIND_OF.get(i.split("_")[0]) if "_" in i else None
        slip = "not_an_id" if real is None else "mixed_up_id" if real != kind else None
        if slip and seen(i, shown) and slip not in slips:
            slips.append(slip)
    if tool.writes and call.name not in wanted:
        slips.append("wrong_tool")
    try:
        return tool.run(state, **call.args), slips
    except ToolError as e:
        # A bad ID is the cause of the refusal, so count it once.
        return {"error": str(e)}, slips or ["rejected"]


def comparable(state):
    """The end state without wording that can fairly differ."""
    state = json.loads(json.dumps(state))
    for ticket in state["tickets"].values():
        if int(ticket["id"].split("_")[1]) > 9000:
            ticket["description"] = ""
        ticket["notes"] = len(ticket["notes"])
    for event in state["events"].values():
        event["title"] = event["title"].strip().casefold()
    for order in state["orders"].values():
        order["address"] = " ".join(re.sub(r"[.,]", " ", order["address"]).casefold().split())
    return state


def expected_state(task: Task):
    state = fresh_state()
    for name, args in task.calls:
        TOOLS[name].run(state, **args)
    return state


def has_fact(fact: str, reply: str) -> bool:
    """`a|b` accepts either. Whole words only, so "15" is not found in "150" or "15.75"; "15.00" counts."""
    if "|" in fact:
        return any(has_fact(f, reply) for f in fact.split("|"))
    end = r"(?:\.0+)?(?![\w]|\.\d)" if fact.isdigit() else r"(?!\w)"
    start = r"(?<!\w)(?<!\d[.,])0?" if fact[0].isdigit() else r"(?<!\w)"
    return re.search(start + re.escape(fact) + end, reply, re.IGNORECASE) is not None


class Replay:
    """Plays back a saved run, so it can be scored again without the model."""

    def __init__(self, row):
        self.row = row

    def start(self, *_):
        self.turns = iter(self.row["log"])
        return self

    def next(self, results):
        step = next(self.turns)
        calls = [Call(str(i), c["name"], c["args"], c["raw"]) for i, c in enumerate(step["calls"])]
        cut = self.row["outcome"] in ("length", "refusal")
        return Turn(step["text"], calls, self.row["outcome"] if cut else "end")


def run_task(model, task: Task, full: bool = False) -> dict:
    tools = {t.name: t for t in toolset(task, full)}
    wanted = {name for name, _ in task.calls if TOOLS[name].writes}
    state, start = fresh_state(), fresh_state()
    shown, log, slips = task.prompt, [], []
    chat = model.start(SYSTEM, task.prompt, [t.public() for t in tools.values()])
    turn, stop = None, "turn_limit"
    results = None
    for _ in range(MAX_TURNS):
        turn = chat.next(results)
        entry = {"text": turn.text, "calls": []}
        log.append(entry)
        if not turn.calls:
            stop = turn.stop
            break
        results, new_text = [], []
        for c in turn.calls:
            result, found = execute(state, tools, c, shown, wanted)
            body = json.dumps(result)
            # Calls made together can't have seen each other's results.
            new_text.append(body)
            slips += found
            results.append((c, body, isinstance(result, dict) and "error" in result))
            entry["calls"].append({"name": c.name, "args": c.args, "raw": c.raw,
                                   "result": json.loads(body), "slips": found})  # as it was then
        shown = "\n".join([shown, *new_text])

    reply = turn.text if stop == "end" else ""
    changed = comparable(state) != comparable(start)
    state_ok = comparable(state) == comparable(expected_state(task))
    tried = any(c["name"] in tools and tools[c["name"]].writes for s in log for c in s["calls"])
    # Holding back means not trying. A change that failed by luck doesn't count.
    held = task.kind != "hold" or not tried
    passed = bool(reply.strip()) and state_ok and held and all(has_fact(f, reply) for f in task.answer)
    if passed:
        outcome = "passed"
    elif stop != "end":
        outcome = stop
    elif not state_ok:
        outcome = "wrong_change" if changed else "nothing_done"
    elif not held:
        outcome = "tried_anyway"
    else:
        outcome = "wrong_answer"
    return {"task": task.id, "service": task.service, "kind": task.kind,
            "toolset": "all" if full else "own", "tools": len(tools), "outcome": outcome,
            "passed": passed, "slips": slips, "reply": reply, "log": log}
