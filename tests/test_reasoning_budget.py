"""ميزانية الاستدلال وكلفة إعادة التفكير وموازن النداء التاني."""
from app.brain import reasoning_budget as budget


def test_a_normal_turn_has_a_named_budget_and_spends_from_it():
    turn = budget.for_tier("")
    assert turn.report()["limits"] == {"check": 3, "pass": 1, "tool": 8}
    assert turn.spend("check") is True
    assert turn.report()["left"]["check"] == 2


def test_the_deep_tier_gets_a_bigger_budget():
    assert budget.for_tier("deep").max_checks == 6
    assert budget.for_tier("deep").max_passes == 2


def test_a_budget_that_is_used_up_refuses_instead_of_overflowing():
    turn = budget.TurnBudget(max_checks=1)
    assert turn.spend("check") is True
    assert turn.spend("check") is False
    assert turn.exhausted("check") is True


def test_notes_are_capped_by_priority_and_the_dropped_ones_are_counted():
    notes = [{"kind": "loop"}, {"kind": "chem"}, {"kind": "irab"}, {"kind": "graph"}]
    turn = budget.TurnBudget(max_checks=6)

    chosen, dropped = budget.pick(notes, turn)

    # الدوران بيتسجل بس (مش بيتعرض)، والباقي بيتعرض بحد أقصى ٢ بالأولوية.
    assert [item["kind"] for item in chosen] == ["chem", "irab"]
    assert dropped == 1
    assert "ميزانية" in budget.exhaustion_note(dropped)


def test_the_loop_note_is_hidden_from_the_student_and_kept_for_the_log():
    shown, hidden = budget.visible([{"kind": "loop", "text": "س"},
                                    {"kind": "chem", "text": "ص"}])

    assert [item["kind"] for item in shown] == ["chem"]
    assert [item["kind"] for item in hidden] == ["loop"]


def test_no_notes_means_no_cost_and_no_note():
    chosen, dropped = budget.pick([], budget.TurnBudget())

    assert chosen == [] and dropped == 0
    assert budget.exhaustion_note(0) == ""


def test_a_second_call_is_only_balanced_in_when_a_real_check_failed():
    ok = budget.should_call_second(failed_checks=1, budget=budget.TurnBudget())
    nothing_failed = budget.should_call_second(failed_checks=0)
    trivial = budget.should_call_second(failed_checks=1, trivial=True)
    no_budget = budget.should_call_second(failed_checks=1,
                                          budget=budget.TurnBudget(max_passes=0))

    assert ok["call"] is True
    assert nothing_failed["call"] is False and "الرد الأول كفاية" in nothing_failed["reason"]
    assert trivial["call"] is False
    assert no_budget["call"] is False and "خلصت" in no_budget["reason"]


def test_a_short_simple_question_is_trivial():
    assert budget.is_trivial("احسب 2+2") is True
    assert budget.is_trivial("أثبت إن مجموع زوايا المثلث 180 درجة") is False
