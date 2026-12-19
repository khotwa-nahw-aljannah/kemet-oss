import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kemet_ext import dispatch, tutor, tutor_path


def test_a_python_lesson_request_gets_the_first_lesson_in_arabic():
    reply = dispatch.handle("عايز درس برمجة بايثون من الأول")
    assert reply.handled is True
    assert reply.capability == "tutor"
    lesson = tutor.LESSONS[0]
    assert lesson.title in reply.text
    assert lesson.concept in reply.text
    assert "def greet(name):" in reply.text


def test_the_default_lesson_has_no_solution_before_the_student_tries():
    reply = dispatch.handle("علمني كود بايثون", person_id="default-lesson")
    assert "مثال محلول" not in reply.text
    assert "مثال شغال" not in reply.text
    lesson = tutor.LESSONS[0]
    assert lesson.concept in reply.text
    assert lesson.prompt in reply.text
    assert lesson.starter.strip().splitlines()[0] in reply.text
    assert lesson.hint in reply.text


def test_the_solution_appears_when_the_student_asks_for_it():
    tutor_path._TUTORS.clear()
    dispatch.handle("عايز درس برمجة بايثون", person_id="asks")
    reply = dispatch.handle("وريني الحل", person_id="asks")
    assert reply.handled is True
    assert "مثال محلول" in reply.text
    assert "⟶" in reply.text
    assert "greet('أحمد')" in reply.text


def test_the_solution_of_a_passed_lesson_is_shown_once():
    tutor_path._TUTORS.clear()
    dispatch.handle("عايز درس برمجة بايثون", person_id="passed")
    tutor_path.remember("passed", tutor.LESSONS[0].id, None)
    after = dispatch.handle("عايز درس برمجة بايثون", person_id="passed")
    assert "حل الدرس اللي عدّيته" in after.text
    again = dispatch.handle("عايز درس برمجة بايثون", person_id="passed")
    assert "حل الدرس اللي عدّيته" not in again.text


def test_a_math_lesson_request_is_not_hijacked_by_the_code_tutor():
    reply = dispatch.handle("عايز درس رياضيات")
    assert reply.capability != "tutor" or reply.handled is False


def test_a_general_code_question_goes_to_the_model():
    reply = dispatch.handle("فيه خطأ في الكود ده مش عارف أحله")
    assert reply.handled is False


def test_progress_is_kept_per_person():
    first = tutor_path.reply_for("عايز درس برمجة", "student-a")
    second = tutor_path.reply_for("عايز درس برمجة", "student-b")
    assert first == second
    machine = tutor_path._TUTORS["student-a"]
    machine.progress.record(tutor.LESSONS[0].id, True)
    later = tutor_path.reply_for("عايز درس برمجة", "student-a")
    assert tutor.LESSONS[0].title not in later
    assert tutor_path.reply_for("عايز درس برمجة", "student-b").count(tutor.LESSONS[0].title) == 1


def test_progress_survives_a_restart_when_a_store_is_used(tmp_path):
    from kemet_ext.tutor_progress import TutorStore

    path = str(tmp_path / "tutor.sqlite")
    store = TutorStore(path, owner="ahmed")
    assert store.passed() == []
    store.record(tutor.LESSONS[0].id)
    store.close()

    # إعادة تشغيل: مخزن جديد على نفس الملف، وآلة دروس جديدة في الذاكرة.
    tutor_path._TUTORS.clear()
    reopened = TutorStore(path, owner="ahmed")
    assert reopened.passed() == [tutor.LESSONS[0].id]
    reply = dispatch.handle("عايز درس برمجة بايثون", person_id="ahmed",
                            tutor_store=reopened)
    assert tutor.LESSONS[0].title not in reply.text
    assert tutor.LESSONS[1].title in reply.text
    reopened.close()


def test_a_passed_lesson_is_written_to_the_store():
    from kemet_ext.tutor_progress import TutorStore

    store = TutorStore(":memory:", owner="sara")
    tutor_path.remember("sara", tutor.LESSONS[0].id, store)
    assert store.passed() == [tutor.LESSONS[0].id]
    store.close()


def test_entry_passes_the_store_through_so_progress_persists(tmp_path):
    from kemet_ext import entry
    from kemet_ext.tutor_progress import TutorStore

    store = TutorStore(str(tmp_path / "t.sqlite"), owner="omar")
    tutor_path._TUTORS.clear()
    first = entry.respond("عايز درس برمجة بايثون", tutor_store=store, person_id="omar")
    assert tutor.LESSONS[0].title in first.text
    store.record(tutor.LESSONS[0].id)

    tutor_path._TUTORS.clear()  # كأن الخدمة اتقفلت وفتحت
    second = entry.respond("عايز درس برمجة بايثون", tutor_store=store, person_id="omar")
    assert tutor.LESSONS[0].title not in second.text
    assert tutor.LESSONS[1].title in second.text
    store.close()
