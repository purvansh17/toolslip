# Qwen/Qwen2.5-0.5B-Instruct

## Tasks passed

| | 8 to 9 tools | 26 tools |
|---|---|---|
| **All tasks** (95% range) | **4 of 30** (5% to 30%) | **3 of 30** (3% to 26%) |
| Lookup | 3 of 9 | 1 of 9 |
| Action | 1 of 6 | 1 of 6 |
| Lookalike | 0 of 9 | 0 of 9 |
| Hold | 0 of 6 | 1 of 6 |

## How failed tasks ended

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Changed the wrong thing | 1 | 1 |
| Changed nothing when it should have | 13 | 13 |
| Tried to make a change when it should have asked | 6 | 5 |
| Gave a wrong or incomplete answer | 6 | 8 |
| Never finished (10-turn limit) | 0 | 0 |
| Reply was cut off | 0 | 0 |
| Refused | 0 | 0 |

## Slips

Tasks where each slip happened at least once.

| | 8 to 9 tools | 26 tools |
|---|---|---|
| Wrote a call that can't be read | 0 | 0 |
| Called a tool that doesn't exist | 0 | 2 |
| Left out an input or gave one of the wrong type | 2 | 1 |
| Used an ID it had never been shown | 16 | 15 |
| Put a name or other words where an ID belongs | 8 | 5 |
| Used a real ID of the wrong kind, such as an order ID for a customer | 1 | 1 |
| Made a valid call that the service refused | 0 | 0 |
| Tried to change something with a tool the task doesn't need | 13 | 11 |
| Any slip | 26 | 25 |
| Slipped but still passed | 0 | 1 |
