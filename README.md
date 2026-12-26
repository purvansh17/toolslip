# toolslip

**How do AI agents go wrong when they call tools?** A pass rate says an agent failed. toolslip says how: it made up an ID, picked a similar but wrong tool, or acted when it should have asked.

It gives a model 30 requests across three fake services (a shop, a calendar and a repairs desk) with 26 tools. Everything runs in memory, so a mistake harms nothing and every run starts from the same data.

## First result

Qwen2.5-0.5B, a very small model, run on a laptop. Each task was tried with only its own service's tools, then with all 26.

| | 8 to 9 tools | 26 tools |
|---|---|---|
| **Tasks passed** (95% range) | **4 of 30** (5% to 30%) | **3 of 30** (3% to 26%) |
| Used a bad ID (made up, a name, or the wrong kind) | 23 of 30 | 21 of 30 |
| Tried to change something with the wrong tool | 13 of 30 | 11 of 30 |

**It never looks anything up first.** 18 tasks need more than one call, such as finding a customer before opening their order. The model made exactly one call in all 60 runs, and passed none of those 18. It guessed instead, with IDs like `1234567890` or `Omar Haddad`.

**More tools made no clear difference.** One task apart is well within chance.

[Full tables](results/Qwen2.5-0.5B-Instruct.md). This is one small model, so it says little about larger ones.

## What it catches

| Slip | Example |
|---|---|
| Made-up ID | `cancel_order("1234567890")` when no such order was mentioned |
| Name used as an ID | `get_customer("Omar Haddad")` |
| Wrong kind of ID | an order ID where a customer ID belongs |
| Wrong tool | closing a ticket when asked to add a note |
| Tool that doesn't exist | `remove_sales_sync(...)` |
| Bad input or unreadable call | a missing field, or broken JSON |

An ID counts as made up if it wasn't in the request or an earlier result, **even when the guess is right**. A lucky guess is still a guess.

## How it scores

Each task lists the calls that solve it. toolslip runs them to get the correct end state, then compares it with what the model left behind. No AI does the judging.

| Task type | Count | Tests |
|---|---|---|
| Lookup | 9 | Finds the answer and changes nothing |
| Action | 6 | Makes the right change |
| Lookalike | 9 | Avoids a similar tool that does the wrong thing |
| Hold | 6 | Asks first when the request is unclear or impossible |

**Reading the runs changed the scoring.** With 8 to 9 tools, the model first passed 10 of 30, including all 6 Hold tasks. But it had tried to make a change in all 6, and was only stopped by its own fake IDs. A blocked attempt now fails, which brought the score down to 4.

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra mlx
uv run toolslip run local        # Apple silicon Mac; downloads the model the first time
```

For Claude, which costs money:

```bash
uv sync --extra claude
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
uv run toolslip run claude --model claude-opus-5-6 --budget 5   # stops once about $5 is spent
```

See what a model did, step by step:

```bash
uv run toolslip show results/Qwen2.5-0.5B-Instruct.jsonl rep-note
```

Tests: `uv run pytest`

## Limits

- One model so far. The Claude connection is tested with a stand-in, not a real request.
- 30 tasks is small, so only large differences between models mean much.
- One try per task, always taking the model's likeliest word.
- Replies are checked for the right facts, not read for false claims. A model could say it did something it didn't.
- "Wrong tool" is judged against one reference solution per task.

Built with Claude Code.
