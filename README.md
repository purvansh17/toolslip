# toolslip

**How do AI agents go wrong when they call tools?** A pass rate says an agent failed. toolslip says how: it made up an ID, picked a similar but wrong tool, or acted when it should have asked.

It gives a model 30 requests across three fake services (a shop, a calendar and a repairs desk) with 26 tools. Everything runs in memory, so a mistake harms nothing and every run starts from the same data.

## Results

Each model tried all 30 tasks twice: once with only that task's own service, once with all 26 tools.

| Model | 8 to 9 tools | 26 tools | Runs with a slip | Cost |
|---|---|---|---|---|
| [Qwen2.5-0.5B](results/Qwen2.5-0.5B-Instruct.md), on a laptop | **4 of 30** | **3 of 30** | 51 of 60 | free |
| [Claude Haiku 5.5](results/claude-haiku-5-5.md) | **30 of 30** | **30 of 30** | 0 of 60 | about $0.03 |
| [Claude Sonnet 5.6](results/claude-sonnet-5-6.md) | **30 of 30** | **30 of 30** | 0 of 60 | about $0.62 |
| [Claude Opus 5.6](results/claude-opus-5-6.md) | **30 of 30** | **30 of 30** | 0 of 60 | about $1.24 |

**These tasks are too easy for current Claude models.** Even the smallest one made no mistakes, so toolslip can't rank them. It can show how a weak model fails. The point where models start to get this right lies somewhere between the two, and I haven't found it yet.

**The small model never looks anything up first.** 18 tasks need more than one call, such as finding a customer before opening their order. Qwen made exactly one call in all 60 runs, and passed none of those 18. It guessed instead, with IDs like `1234567890` or `Omar Haddad`. It used a bad ID in 23 of 30 runs with 8 to 9 tools, and 21 of 30 with all 26.

**More tools made no clear difference.** Qwen passed one task fewer, which is well within chance.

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

**Reading the runs changed the scoring.** With 8 to 9 tools, Qwen first passed 10 of 30, including all 6 Hold tasks. But it had tried to make a change in all 6, and was only stopped by its own fake IDs. A blocked attempt now fails, which brought the score down to 4.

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

- Four models, and nothing yet between a very small one and Claude.
- 30 tasks is small, so only large differences between models mean much.
- One try per task and tool set. Qwen always takes its likeliest word, so it repeats exactly; Claude, run at medium effort, may not.
- Replies are checked for the right facts, not read for false claims. A model could say it did something it didn't.
- "Wrong tool" is judged against one reference solution per task.

Built with Claude Code.
