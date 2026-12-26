# toolslip

**How do AI agents go wrong when they call tools?** A pass rate says an agent failed. toolslip says how: it made up an ID, picked a similar but wrong tool, or acted when it should have asked.

It gives a model 30 requests across three fake services (a shop, a calendar and a repairs desk) with 26 tools. Everything runs in memory, so a mistake harms nothing and every run starts from the same data.

## Results

**Small models guess instead of looking things up, and going from 0.5B to 3B didn't fix it.**

Each model tried all 30 tasks twice: once with only that task's own service, once with all 26 tools.

| Model | Passed, 8 to 9 tools | Passed, 26 tools | Used a bad ID | Started with the right lookup |
|---|---|---|---|---|
| [Qwen2.5-0.5B](results/Qwen2.5-0.5B-Instruct.md) | 4 of 30 | 3 of 30 | 44 of 60 | 0 of 34 |
| [Qwen2.5-0.5B, 4-bit](results/Qwen2.5-0.5B-Instruct-4bit.md) | 3 of 30 | 6 of 30 | 24 of 60 | 1 of 34 |
| [Qwen2.5-1.5B, 4-bit](results/Qwen2.5-1.5B-Instruct-4bit.md) | 6 of 30 | 8 of 30 | 41 of 60 | 0 of 34 |
| [Qwen2.5-3B, 4-bit](results/Qwen2.5-3B-Instruct-4bit.md) | 7 of 30 | 6 of 29 | 44 of 59 | 0 of 34 |
| [Claude Haiku 5.5](results/claude-haiku-5-5.md) | **30 of 30** | **30 of 30** | 0 of 60 | 32 of 34 |
| [Claude Sonnet 5.6](results/claude-sonnet-5-6.md) | **30 of 30** | **30 of 30** | 0 of 60 | 33 of 34 |
| [Claude Opus 5.6](results/claude-opus-5-6.md) | **30 of 30** | **30 of 30** | 0 of 60 | 32 of 34 |

The last column covers the 17 tasks that take more than one step to complete, such as finding a customer before opening their order.

**No Qwen model completed any of those 17 tasks.** They guessed the ID instead, with values like `1234567890` or `Omar Haddad`. What they passed was mostly tasks that need one call at most. The differences between their pass counts are small enough to be chance.

**3B tries again after an error, but usually with another guess.** Told that no ticket had its made-up ID, it changed the technician's ID from `plumber_456` to `plumber_789` and sent the same ticket ID again.

**These tasks are too easy for current Claude models.** Even the smallest made no mistakes, so toolslip can't rank them. All 180 Claude runs together cost about $1.89.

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

**Reading the runs caught two mistakes in the setup.**

**The scoring was too kind.** With 8 to 9 tools, Qwen first passed 10 of 30, including all 6 Hold tasks. But it had tried to make a change in all 6, and was only stopped by its own fake IDs. A blocked attempt now fails, which brought the score down to 4.

**Two models were given bad instructions.** The 4-bit copies of 1.5B and 3B carried an old typo in their prompt template, which told them to write calls in double braces. 3B did as it was told, and every call was unreadable. toolslip now makes the same correction Qwen did, and both models were run again.

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra mlx
uv run toolslip run local        # Apple silicon Mac; downloads the model the first time
uv run toolslip run local --model mlx-community/Qwen2.5-3B-Instruct-4bit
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

- Two model families. The Qwen models stop at 3B, so this doesn't show where models start to look things up.
- 1.5B and 3B were run only in compressed 4-bit form, to fit in a laptop's memory. The 4-bit 0.5B is there to check what compression changes.
- One 3B run is missing (`rep-rent` with all 26 tools). The laptop ran short of memory and I stopped it.
- 30 tasks is small, so only large differences between models mean much.
- One try per task and tool set. Qwen always takes its likeliest word, so it repeats exactly; Claude, run at medium effort, may not.
- Replies are checked for the right facts, not read for false claims. A model could say it did something it didn't.
- "Wrong tool" is judged against one reference solution per task.

Built with Claude Code.
