import pytest

from kemet_ext import companion_memory as cm
from kemet_ext.companion_memory import CompanionMemory, MemoryError


def mem():
    return CompanionMemory(":memory:")


def test_a_message_needs_a_person_id():
    with pytest.raises(MemoryError):
        mem().add_message("", "user", "أهلاً")


def test_the_recent_window_is_clipped_by_tokens_not_messages():
    m = mem()
    for i in range(10):
        m.add_message("p1", "user", "كلمة " * 5)
    assert len(m.recent("p1", max_tokens=60)) == 6


def test_the_window_keeps_chronological_order():
    m = mem()
    m.add_message("p1", "user", "أول")
    m.add_message("p1", "assistant", "تاني")
    assert m.recent("p1") == [("user", "أول"), ("assistant", "تاني")]


def test_two_people_never_see_each_other():
    m = mem()
    m.add_message("p1", "user", "سر p1")
    m.add_message("p2", "user", "كلام p2")
    assert [t for _, t in m.recent("p2")] == ["كلام p2"]
    m.remember("p1", "الاسم", "أحمد", source_message_id="msg-1", verify_source=False)
    assert m.facts("p2") == []


def test_a_fact_must_name_its_source_message():
    with pytest.raises(MemoryError):
        mem().remember("p1", "الاسم", "أحمد", source_message_id="", verify_source=False)


def test_a_newer_fact_replaces_the_value_and_its_source():
    m = mem()
    m.remember("p1", "المدينة", "دمياط", source_message_id="msg-1", verify_source=False)
    m.remember("p1", "المدينة", "القاهرة", source_message_id="msg-9", verify_source=False)
    facts = m.facts("p1")
    assert len(facts) == 1 and facts[0].value == "القاهرة" and facts[0].source_message_id == "msg-9"


def test_a_summary_can_be_replaced():
    m = mem()
    m.set_summary("p1", "ملخص أول")
    m.set_summary("p1", "ملخص تاني")
    assert m.summary("p1") == "ملخص تاني"


def test_forgetting_one_fact_keeps_the_others():
    m = mem()
    m.remember("p1", "الاسم", "أحمد", source_message_id="m1", verify_source=False)
    m.remember("p1", "المدينة", "دمياط", source_message_id="m2", verify_source=False)
    m.forget("p1", "المدينة")
    assert [f.key for f in m.facts("p1")] == ["الاسم"]


def test_deleting_a_person_clears_every_layer():
    m = mem()
    m.add_message("p1", "user", "كلام")
    m.set_summary("p1", "ملخص")
    m.remember("p1", "الاسم", "أحمد", source_message_id="m1", verify_source=False)
    m.delete_person("p1")
    assert m.everything_for("p1") == {"recent": [], "summary": "", "facts": [], "events": []}


def test_an_unknown_role_is_refused():
    with pytest.raises(MemoryError):
        mem().add_message("p1", "system", "x")


def test_a_fact_cannot_come_from_the_bots_own_words():
    m = mem()
    m.add_message("p1", "assistant", "اسمك أحمد صح؟", message_id="bot-1")
    with pytest.raises(MemoryError):
        m.remember("p1", "الاسم", "أحمد", source_message_id="bot-1", verify_source=True)


def test_a_verified_fact_needs_a_real_user_message():
    m = mem()
    m.add_message("p1", "user", "اسمي أحمد", message_id="u-1")
    fact = m.remember("p1", "الاسم", "أحمد", source_message_id="u-1", verify_source=True)
    assert fact.value == "أحمد"
    with pytest.raises(MemoryError):
        m.remember("p1", "المدينة", "دمياط", source_message_id="u-404", verify_source=True)


def test_the_same_message_does_not_create_two_events():
    m = mem()
    m.add_event("p1", "امتحان", "امتحان الفيزياء الخميس", source_message_id="u-1")
    m.add_event("p1", "امتحان", "امتحان الفيزياء الخميس", source_message_id="u-1")
    assert len(m.events("p1")) == 1


def test_events_are_isolated_per_person():
    m = mem()
    m.add_event("p1", "سفر", "مسافر أسكندرية", source_message_id="u-1")
    assert m.events("p2") == []


def test_an_event_must_name_its_message():
    with pytest.raises(MemoryError):
        mem().add_event("p1", "سفر", "مسافر", source_message_id="")


def test_the_same_token_scale_as_the_context_budget():
    from kemet_ext import context_budget

    text = "كلمة كلمة كلمة كلمة كلمة"
    assert cm.tokens(text) == context_budget.tokens(text)
