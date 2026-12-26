# Qwen2.5-0.5B-Instruct, 4-bit

## Tasks passed

| | 8 to 9 tools | 26 tools |
|---|---|---|
| **All tasks** (95% range) | **3 of 30** (3% to 26%) | **6 of 30** (10% to 37%) |
| Lookup | 1 of 9 | 0 of 9 |
| Action | 1 of 6 | 1 of 6 |
| Lookalike | 0 of 9 | 0 of 9 |
| Hold | 1 of 6 | 5 of 6 |

## How failed tasks ended

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Changed the wrong thing | 0 | 0 |
| Changed nothing when it should have | 12 | 14 |
| Tried to make a change when it should have asked | 5 | 1 |
| Gave a wrong or incomplete answer | 8 | 9 |
| Never finished (10-turn limit) | 1 | 0 |
| Reply was cut off | 1 | 0 |
| Refused | 0 | 0 |

## Slips

Tasks where each slip happened at least once.

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Wrote a call that can't be read | 0 | 1 |
| Called a tool that doesn't exist | 2 | 4 |
| Left out an input or gave one of the wrong type | 3 | 5 |
| Used an ID it had never been shown | 11 | 5 |
| Put a name or other words where an ID belongs | 5 | 3 |
| Used a real ID of the wrong kind, such as an order ID for a customer | 1 | 0 |
| Made a valid call that the service refused | 0 | 0 |
| Tried to change something with a tool the task doesn't need | 9 | 2 |
| Any slip | 22 | 17 |
| Slipped but still passed | 1 | 2 |
