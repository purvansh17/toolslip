# Qwen2.5-3B-Instruct, 4-bit

## Tasks passed

| | 8 to 9 tools | 26 tools |
|---|---|---|
| **All tasks** (95% range) | **7 of 30** (12% to 41%) | **6 of 29** (10% to 38%) |
| Lookup | 5 of 9 | 4 of 9 |
| Action | 1 of 6 | 1 of 6 |
| Lookalike | 1 of 9 | 1 of 9 |
| Hold | 0 of 6 | 0 of 5 |

## How failed tasks ended

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Changed the wrong thing | 0 | 0 |
| Changed nothing when it should have | 11 | 8 |
| Tried to make a change when it should have asked | 5 | 5 |
| Gave a wrong or incomplete answer | 3 | 5 |
| Never finished (10-turn limit) | 4 | 5 |
| Reply was cut off | 0 | 0 |
| Refused | 0 | 0 |

## Slips

Tasks where each slip happened at least once.

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Wrote a call that can't be read | 2 | 0 |
| Called a tool that doesn't exist | 0 | 2 |
| Left out an input or gave one of the wrong type | 1 | 1 |
| Used an ID it had never been shown | 13 | 12 |
| Put a name or other words where an ID belongs | 13 | 13 |
| Used a real ID of the wrong kind, such as an order ID for a customer | 0 | 0 |
| Made a valid call that the service refused | 0 | 0 |
| Tried to change something with a tool the task doesn't need | 8 | 7 |
| Any slip | 23 | 24 |
| Slipped but still passed | 0 | 1 |
