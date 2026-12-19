"""The study lane recognises a syllabus question and nothing else."""

from app.brain.study_lane import is_study_question



def test_a_word_that_contains_a_study_word_is_not_study():
    # «معلومة» فيها «علوم»: لازم ما تروحش مسار الدراسة.
    assert is_study_question("خد عندك معلومة عني: اسم مدرستي الثانوية") is False


def test_the_article_is_ignored():
    assert is_study_question("اشرحلي الاعراب") is True
    assert is_study_question("إعراب كلمة الطالب") is True


def test_a_question_about_himself_is_not_a_web_search():
    from app import web_search

    assert web_search.needs_search("انا في سنة كام ومدرستي ايه؟") is False
    assert web_search.needs_search("اسمي ايه؟") is False
    assert web_search.needs_search("سعر الدولار النهاردة؟") is True


def test_a_question_about_himself_with_no_memory_gets_the_honest_line():
    from app.brain.drafting import MEMORY_NOTHING_LINE, BrainService

    service = BrainService.__new__(BrainService)
    line = service._recall_guard(
        question="انا في سنة كام ومدرستي ايه؟",
        inbound_text="انا في سنة كام ومدرستي ايه؟",
        memories=[], history=[],
    )
    assert line == MEMORY_NOTHING_LINE


def test_a_web_fact_question_is_not_treated_as_about_him():
    from app.brain.drafting import BrainService

    service = BrainService.__new__(BrainService)
    assert service._recall_guard(
        question="سعر الدولار النهاردة؟", inbound_text="سعر الدولار النهاردة؟",
        memories=[], history=[],
    ) is None
