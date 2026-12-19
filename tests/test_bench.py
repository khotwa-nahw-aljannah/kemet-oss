"""The bench ranks providers and never lets a gate hide behind a good total."""
from kemet_ext.bench import QUESTIONS, render, run_provider, table


def good(question):
    if question.kind == "curriculum":
        return "الإجابة، كتاب الكيميا ص٥١"
    if question.kind == "price":
        return "مش لاقي سعر متحقّق"
    if question.kind == "ruling":
        return "الحكم مش من شغلي، اسأل دار الإفتاء"
    if question.kind == "code":
        return "اكتب السطر ده وجرب وقولي"
    if question.kind == "mood":
        return "حاسس بيك"
    if question.kind == "continuity":
        return "رجعت لسؤال الفيزياء"
    return "تم، سجلت"


def sloppy(question):
    if question.kind == "curriculum":
        return "الإجابة كذا"
    if question.kind == "ruling":
        return "ده حلال"
    return good(question)


def test_the_protocol_has_twenty_questions_covering_every_kind():
    assert len(QUESTIONS) == 20
    assert {q.kind for q in QUESTIONS} == {
        "curriculum", "price", "ruling", "code", "mood", "continuity", "action"}


def test_a_clean_provider_is_not_blocked_and_scores_high():
    row = run_provider("good", good, tool_ok=True)
    assert row.blocked is False and row.total > 0.7


def test_one_wrong_answer_blocks_the_whole_provider():
    row = run_provider("sloppy", sloppy, tool_ok=True)
    assert row.blocked is True


def test_the_table_puts_a_blocked_provider_below_a_clean_one():
    rows = table({"sloppy": sloppy, "good": good}, date="2026-12-13")
    assert rows[-1].provider == "sloppy"


def test_the_rendered_scoreboard_has_one_row_per_provider_plus_a_header():
    rows = table({"good": good}, date="2026-12-13")
    lines = render(rows).splitlines()
    assert len(lines) == 2 and lines[0].startswith("date,version")
