"""Turns saved runs into a Markdown report."""

from collections import Counter
from math import sqrt

from .run import SLIPS

KINDS = ("lookup", "action", "lookalike", "hold")
OUTCOMES = {
    "wrong_change": "Changed the wrong thing", "nothing_done": "Changed nothing when it should have",
    "tried_anyway": "Tried to make a change when it should have asked",
    "wrong_answer": "Gave a wrong or incomplete answer", "turn_limit": "Never finished (10-turn limit)",
    "length": "Reply was cut off", "refusal": "Refused",
}


def interval(k, n, z=1.96):
    """Wilson 95% range for k out of n."""
    if not n:
        return 0.0, 0.0
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def share(runs):
    k, n = sum(r["passed"] for r in runs), len(runs)
    return f"{k} of {n}" if n else "-"


def report(rows, name):
    sets = [s for s in ("own", "all") if any(r["toolset"] == s for r in rows)]
    group = {s: [r for r in rows if r["toolset"] == s] for s in sets}
    label = {}
    for s in sets:
        sizes = sorted({r["tools"] for r in group[s]})
        label[s] = f"{sizes[0]} to {sizes[-1]} tools" if len(sizes) > 1 else f"{sizes[0]} tools"
    head = "| | " + " | ".join(label[s] for s in sets) + " |\n|---|" + "---|" * len(sets)

    def table(lines):
        return "\n".join([head] + [f"| {k} | " + " | ".join(v) + " |" for k, v in lines])

    def total(runs):
        low, high = interval(sum(r["passed"] for r in runs), len(runs))
        return f"**{share(runs)}** ({low:.0%} to {high:.0%})"

    passed = [("**All tasks** (95% range)", [total(group[s]) for s in sets])]
    passed += [(k.capitalize(), [share([r for r in group[s] if r["kind"] == k]) for s in sets]) for k in KINDS]
    ends = [(text, [str(Counter(r["outcome"] for r in group[s])[key]) for s in sets])
            for key, text in OUTCOMES.items()]
    slips = [(text[0].upper() + text[1:], [str(sum(key in r["slips"] for r in group[s])) for s in sets])
             for key, text in SLIPS.items()]
    slips.append(("Any slip", [str(sum(bool(r["slips"]) for r in group[s])) for s in sets]))
    slips.append(("Slipped but still passed",
                  [str(sum(bool(r["slips"]) and r["passed"] for r in group[s])) for s in sets]))
    return (f"# {name}\n\n## Tasks passed\n\n{table(passed)}\n\n## How failed tasks ended\n\n{table(ends)}\n\n"
            f"## Slips\n\nTasks where each slip happened at least once.\n\n{table(slips)}\n")
