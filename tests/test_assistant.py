"""The smallest complete loop: message in, honest short answer out."""
from datetime import datetime, timezone

from kemet_ext.assistant import handle
from kemet_ext.tasks import TaskStore

NOW = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)


def test_a_reminder_creates_a_task_with_its_real_time():
    store = TaskStore()
    answer = handle("فكرني أذاكر الفيزياء بكرة", store, now=NOW)
    assert "الفيزياء" in answer and "2026-12-14 09:00" in answer
    assert [t.title for t in store.list()] == ["أذاكر الفيزياء"]


def test_a_task_without_a_time_asks_instead_of_inventing_one():
    store = TaskStore()
    answer = handle("فكرني أشتري دفتر", store, now=NOW)
    assert "مفيش ميعاد" in answer
    assert store.list()[0].due is None


def test_a_status_question_lists_what_is_left():
    store = TaskStore()
    handle("فكرني أذاكر الفيزياء بكرة", store, now=NOW)
    assert "الفيزياء" in handle("إيه اللي ورايا؟", store, now=NOW)


def test_a_status_question_with_nothing_says_so():
    assert handle("مهامي", TaskStore(), now=NOW) == "مفيش مهام مسجلة."


def test_an_ordinary_question_is_left_to_the_model():
    assert handle("إزاي أذاكر الفيزياء؟", TaskStore(), now=NOW) == ""


def test_an_empty_task_asks_for_the_task_instead_of_creating_one():
    store = TaskStore()
    answer = handle("فكرني", store, now=NOW)
    assert "المهمة" in answer and store.list() == []


def test_the_answer_never_claims_more_than_was_stored():
    store = TaskStore()
    answer = handle("ذكرني أكلم مستر أحمد الخميس", store, now=NOW)
    assert "أكلم مستر أحمد" in answer
    assert store.list()[0].status == "new"


def test_a_daily_reminder_is_recognised_as_recurring():
    answer = handle("فكرني كل يوم الساعة 7 أذاكر الفيزياء", TaskStore(), now=NOW)
    assert "كل يوم" in answer and "2026-12-14 07:00" in answer


def test_a_weekly_reminder_names_its_weekday():
    answer = handle("فكرني كل أسبوع الخميس الساعة 9 مراجعة", TaskStore(), now=NOW)
    assert "كل أسبوع" in answer and "2026-12-17 09:00" in answer


def test_a_recurring_request_without_a_task_asks_for_it():
    assert "أفكرك" in handle("فكرني كل يوم", TaskStore(), now=NOW)
