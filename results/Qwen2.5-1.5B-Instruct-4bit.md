# Qwen2.5-1.5B-Instruct, 4-bit

## Tasks passed

| | 8 to 9 tools | 26 tools |
|---|---|---|
| **All tasks** (95% range) | **6 of 30** (10% to 37%) | **8 of 30** (14% to 44%) |
| Lookup | 5 of 9 | 4 of 9 |
| Action | 1 of 6 | 1 of 6 |
| Lookalike | 0 of 9 | 1 of 9 |
| Hold | 0 of 6 | 2 of 6 |

## How failed tasks ended

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Changed the wrong thing | 0 | 0 |
| Changed nothing when it should have | 14 | 13 |
| Tried to make a change when it should have asked | 6 | 4 |
| Gave a wrong or incomplete answer | 4 | 5 |
| Never finished (10-turn limit) | 0 | 0 |
| Reply was cut off | 0 | 0 |
| Refused | 0 | 0 |

## Slips

Tasks where each slip happened at least once.

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Wrote a call that can't be read | 0 | 1 |
| Called a tool that doesn't exist | 0 | 2 |
| Left out an input or gave one of the wrong type | 3 | 2 |
| Used an ID it had never been shown | 15 | 15 |
| Put a name or other words where an ID belongs | 6 | 3 |
| Used a real ID of the wrong kind, such as an order ID for a customer | 1 | 1 |
| Made a valid call that the service refused | 0 | 0 |
| Tried to change something with a tool the task doesn't need | 6 | 5 |
| Any slip | 25 | 24 |
| Slipped but still passed | 1 | 3 |
