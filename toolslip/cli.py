import argparse
import json
from pathlib import Path

from .report import report
from .run import Replay, run_task
from .tasks import TASKS


def main():
    p = argparse.ArgumentParser(prog="toolslip", description="Measure how AI agents go wrong when they call tools.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the tasks and write a report")
    r.add_argument("backend", choices=("local", "claude"))
    r.add_argument("--model", help="model name; each backend has a default")
    r.add_argument("--effort", default="medium", help="Claude only")
    r.add_argument("--budget", type=float, default=5.0,
                   help="Claude only: stop before the next request once this many dollars are spent")
    r.add_argument("--tools", choices=("own", "all", "both"), default="both",
                   help="offer only the task's own service, every service, or test both")
    r.add_argument("--task", action="append", help="run only this task; can be repeated")
    r.add_argument("--out", type=Path, default=Path("results"))
    s = sub.add_parser("show", help="print one saved run step by step")
    s.add_argument("file", type=Path)
    s.add_argument("task")
    s.add_argument("--tools", choices=("own", "all"), default="own")
    s = sub.add_parser("rescore", help="score a saved file again without running the model")
    s.add_argument("file", type=Path)
    a = p.parse_args()

    if a.cmd == "show":
        for row in map(json.loads, a.file.read_text().splitlines()):
            if row["task"] == a.task and row["toolset"] == a.tools:
                for step in row["log"]:
                    if step["text"]:
                        print("says:  ", step["text"])
                    for c in step["calls"]:
                        print("calls: ", c["name"], json.dumps(c["args"]) if c["args"] is not None else c["raw"])
                        print("gets:  ", json.dumps(c["result"]), *(f"[{x}]" for x in c["slips"]))
                print("result:", row["outcome"])
                return
        p.error("no such run in that file")

    if a.cmd == "rescore":
        by_id = {t.id: t for t in TASKS}
        old = [json.loads(line) for line in a.file.read_text().splitlines()]
        new = [run_task(Replay(r), by_id[r["task"]], r["toolset"] == "all") for r in old]
        for before, after in zip(old, new):
            same = [[c["result"] for c in s["calls"]] for s in before["log"]] == \
                   [[c["result"] for c in s["calls"]] for s in after["log"]]
            if not same:
                p.error(f"{before['task']} gets different results now, so it needs a new run")
        text = report(new, a.file.with_suffix(".md").read_text().splitlines()[0].removeprefix("# "))
        a.file.write_text("".join(json.dumps(r) + "\n" for r in new))
        a.file.with_suffix(".md").write_text(text)
        print(text)
        return

    from . import models
    kw = {"model": a.model} if a.model else {}
    model = models.Local(**kw) if a.backend == "local" else models.Claude(effort=a.effort, budget=a.budget, **kw)
    known = {t.id for t in TASKS}
    if bad := set(a.task or ()) - known:
        p.error(f"unknown task: {', '.join(sorted(bad))}")
    tasks = [t for t in TASKS if not a.task or t.id in a.task]
    a.out.mkdir(parents=True, exist_ok=True)
    slug = model.name.split("/")[-1].split(" ")[0]
    rows = []
    with open(a.out / f"{slug}.jsonl", "w") as f:
        for full in {"own": [False], "all": [True], "both": [False, True]}[a.tools]:
            for t in tasks:
                try:
                    row = run_task(model, t, full)
                except models.OverBudget as e:
                    p.exit(1, f"{e} {len(rows)} finished runs are saved in {f.name}; no report was written.\n")
                rows.append(row)
                f.write(json.dumps(row) + "\n")
                f.flush()
                print(f"{'all' if full else 'own'}  {t.id:22} {row['outcome']:13} {' '.join(row['slips'])}", flush=True)
    if a.backend == "claude":
        print(f"Spent about ${model.spent:.2f}")
    text = report(rows, model.name)
    (a.out / f"{slug}.md").write_text(text)
    print("\n" + text)
