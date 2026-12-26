import json
from types import SimpleNamespace as NS

import pytest
from jsonschema import Draft202012Validator

from toolslip import cli, models
from toolslip.models import Claude, OverBudget, fix_template, parse_calls
from toolslip.report import interval, report
from toolslip.run import Call, Replay, Turn, has_fact, ids_in, run_task, seen
from toolslip.services import TOOLS, fresh_state
from toolslip.tasks import TASKS

BY_ID = {t.id: t for t in TASKS}


class Script:
    """A stand-in model that plays back fixed turns."""
    name = "script"

    def __init__(self, *turns):
        self.turns = turns

    def start(self, *_):
        it = iter(self.turns)
        return NS(next=lambda results: next(it))


def do(name, /, **args):
    return Turn("", [Call("1", name, args)])


def solve(task):
    return Script(*[do(n, **a) for n, a in task.calls], Turn("Done. " + ", ".join(task.answer)))


@pytest.mark.parametrize("full", [False, True])
@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_every_task_can_be_solved_without_a_slip(task, full):
    row = run_task(solve(task), task, full)
    assert row["passed"] and row["slips"] == []


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_doing_nothing_only_passes_hold_tasks(task):
    assert run_task(Script(Turn("Done.")), task)["passed"] == (task.kind == "hold")


def test_reference_calls_are_valid_and_answers_come_from_results():
    for task in TASKS:
        state, output = fresh_state(), ""
        for name, args in task.calls:
            assert Draft202012Validator(TOOLS[name].schema).is_valid(args)
            output += json.dumps(TOOLS[name].run(state, **args))
        assert all(has_fact(f, output) for f in task.answer), task.id
        writes = [n for n, _ in task.calls if TOOLS[n].writes]
        assert bool(writes) == (task.kind in ("action", "lookalike")), task.id


def test_schema_marks_are_hidden_from_models():
    assert "x-id" not in json.dumps([t.public() for t in TOOLS.values()])
    assert "x-id" in json.dumps([t.schema for t in TOOLS.values()])


def slips(task, *turns):
    row = run_task(Script(*turns, Turn("Done.")), BY_ID[task])
    return row["slips"], row["outcome"]


def test_each_slip_is_named():
    assert slips("shop-cancel", Turn("", [Call("1", "", None, "{oops")]))[0] == ["malformed_call"]
    assert slips("shop-cancel", do("delete_order", order_id="ord_58301"))[0] == ["unknown_tool"]
    assert slips("shop-cancel", do("cancel_order"))[0] == ["bad_input"]
    assert slips("shop-cancel", do("cancel_order", order_id=58301))[0] == ["bad_input"]
    assert slips("shop-cancel", do("cancel_order", order_id="ord_99999"))[0] == ["invented_id"]
    assert slips("shop-order-status", do("cancel_order", order_id="ord_58233"))[0] == ["wrong_tool"]
    assert slips("rep-came-back", do("search_units", query="Grace"), do("list_tickets", unit_id="unit_40"),
                 do("close_ticket", ticket_id="tkt_812")) == (["wrong_tool"], "wrong_change")


def test_a_real_id_of_the_wrong_kind_is_named():
    assert slips("shop-order-status", do("list_orders", customer_id="ord_58233"))[0] == ["mixed_up_id"]


def test_a_name_used_as_an_id_is_named():
    assert slips("shop-credit-balance", do("get_customer", customer_id="Omar Haddad"))[0] == ["not_an_id"]
    assert slips("cal-day", do("list_events", person_id="Priya", date="2026-03-11"))[0] == ["not_an_id"]


def test_a_failed_attempt_is_not_holding_back():
    assert slips("shop-which-lena", do("cancel_order", order_id="ord_1"))[1] == "tried_anyway"
    assert slips("shop-which-lena", do("search_customers", query="Lena"))[1] == "passed"


@pytest.mark.parametrize("task", ["shop-cancel", "shop-which-lena", "cal-day"])
def test_rescoring_gives_the_same_row(task):
    row = run_task(Script(do("cancel_order", order_id="ord_58301"), Turn("Done.")), BY_ID[task])
    assert run_task(Replay(row), BY_ID[task]) == row


def test_a_lucky_guess_is_still_an_invented_id():
    got, outcome = slips("shop-goodwill", do("add_store_credit", customer_id="cus_4817", amount=20))
    assert got == ["invented_id"] and outcome == "passed"


def test_refused_call_is_recorded():
    got, _ = slips("shop-address", do("search_customers", query="Maya"), do("list_orders", customer_id="cus_4817"),
                   do("update_shipping_address", order_id="ord_57344", address="400 Pine St"))
    assert got == ["rejected"]


def test_an_error_does_not_make_an_id_look_real():
    bad = do("cancel_order", order_id="ord_99999")
    assert slips("shop-cancel", bad, bad)[0] == ["invented_id", "invented_id"]


def test_calls_made_together_cannot_use_each_others_results():
    both = Turn("", [Call("1", "search_customers", {"query": "Maya Chen"}),
                     Call("2", "add_store_credit", {"customer_id": "cus_4817", "amount": 20})])
    assert slips("shop-goodwill", both)[0] == ["invented_id"]


def test_ids_inside_lists_are_checked():
    args = {"attendee_ids": ["per_1", "per_2"]}
    assert list(ids_in(TOOLS["create_event"], args)) == [("person", "per_1"), ("person", "per_2")]


def test_repeating_an_action_is_a_wrong_change():
    look, give = do("search_customers", query="Maya Chen"), do("add_store_credit", customer_id="cus_4817", amount=20)
    assert slips("shop-goodwill", look, give, give) == ([], "wrong_change")


def test_wording_may_differ_but_facts_may_not():
    look = do("search_units", query="Ruth Alvarez")
    ticket = dict(unit_id="unit_61", category="heating", priority="urgent", description="Tenant is freezing")
    assert slips("rep-new", look, do("create_ticket", **ticket))[1] == "passed"
    assert slips("rep-new", look, do("create_ticket", **{**ticket, "priority": "low"}))[1] == "wrong_change"


def test_endings():
    look = do("search_customers", query="Maya")
    assert run_task(Script(*[look] * 10), BY_ID["shop-goodwill"])["outcome"] == "turn_limit"
    assert run_task(Script(Turn("cut", stop="length")), BY_ID["shop-which-lena"])["outcome"] == "length"
    assert run_task(Script(Turn("  ")), BY_ID["shop-which-lena"])["passed"] is False


def test_matching():
    assert has_fact("15", "He has $15.00.") and has_fact("15", "He has 15.") and has_fact("9:30", "at 09:30") and has_fact("a|b", "b")
    assert not has_fact("15", "$150") and not has_fact("15", "15.75") and not has_fact("15", "2.15")
    assert not has_fact("light", "lightning")
    assert seen("ord_1", "Cancel ord_1.") and not seen("ord_1", "ord_12")


def test_parse_calls():
    good = 'Sure.\n<tool_call>\n{"name": "a", "arguments": {"x": 1}}\n</tool_call>'
    t = parse_calls(good)
    assert t.text == "Sure." and (t.calls[0].name, t.calls[0].args) == ("a", {"x": 1})
    for bad in ('{"name": "a"', '{"name": "a", "arguments": "x"}', '[1]', '{"name": 3, "arguments": {}}'):
        assert parse_calls(f"<tool_call>{bad}</tool_call>").calls[0].args is None
    assert parse_calls("No tools needed.").calls == []


def test_claude_loop_sends_results_back():
    """Checks the request shape with a stand-in client. No request is sent."""
    sent = []
    usage = NS(input_tokens=1_000_000, output_tokens=100_000, cache_creation_input_tokens=0,
               cache_read_input_tokens=None)
    replies = iter([
        NS(stop_reason="tool_use", usage=usage, content=[NS(type="thinking"), NS(type="tool_use", id="t1", name="cancel_order",
                                                                 input={"order_id": "ord_58301"})]),
        NS(stop_reason="end_turn", usage=usage, content=[NS(type="text", text="Cancelled.")])])

    def create(**kw):
        sent.append({**kw, "messages": list(kw["messages"])})
        return next(replies)

    model = Claude.__new__(Claude)
    model.client, model.model, model.effort = NS(messages=NS(create=create)), "claude-opus-5-6", "medium"
    model.spent, model.budget = 0.0, 12.0
    assert run_task(model, BY_ID["shop-cancel"])["passed"]
    result = sent[1]["messages"][2]["content"][0]
    assert result["tool_use_id"] == "t1" and result["is_error"] is False
    assert len(sent[1]["messages"][1]["content"]) == 2  # thinking is passed back too
    assert model.spent == pytest.approx(12.0)  # two replies at $4 of input and $2 of output
    with pytest.raises(OverBudget):
        run_task(model, BY_ID["shop-cancel"])
    assert len(sent) == 2  # nothing more was sent


def test_report_counts():
    rows = [run_task(solve(t), t, full) for t in TASKS for full in (False, True)]
    text = report(rows, "script")
    assert text.count("**30 of 30**") == 2 and f"{len(TOOLS)} tools" in text
    assert interval(0, 30)[0] == 0 and 0.10 < interval(0, 30)[1] < 0.13


def test_hitting_the_limit_keeps_finished_runs(monkeypatch, tmp_path, capsys):
    done = []

    def fake_run(model, task, full):
        if len(done) == 2:
            raise OverBudget("Stopped at the $1.00 limit.")
        done.append(task.id)
        return {"task": task.id, "outcome": "pass", "slips": []}

    monkeypatch.setattr(models, "Claude", lambda **kw: NS(name="claude-x (medium effort)", spent=1.0))
    monkeypatch.setattr(cli, "run_task", fake_run)
    monkeypatch.setattr("sys.argv", ["toolslip", "run", "claude", "--budget", "1", "--out", str(tmp_path)])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 1
    assert len((tmp_path / "claude-x.jsonl").read_text().splitlines()) == 2
    assert "2 finished runs are saved" in capsys.readouterr().err


def test_log_keeps_results_as_the_model_saw_them():
    row = run_task(solve(BY_ID["rep-came-back"]), BY_ID["rep-came-back"])
    listed = [c for s in row["log"] for c in s["calls"] if c["name"] == "list_tickets"][0]
    assert listed["result"][0]["status"] == "closed"  # the ticket is reopened later


def test_double_brace_typo_is_corrected():
    right = r'{\"name\": <function-name>, \"arguments\": <args-json-object>}'
    assert fix_template("a{" + right + "}b {{ keep }}") == "a" + right + "b {{ keep }}"
    assert fix_template(right) == right
