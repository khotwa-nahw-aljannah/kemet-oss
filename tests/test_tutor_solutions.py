"""كل درس له حل مرجعي، وكل حل بيعدّي فحوص درسه فعليًا."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from kemet_ext import tutor, tutor_path
from kemet_ext.tutor_solutions import SOLUTIONS, solution_for


def test_every_lesson_has_a_solution():
    missing = [lesson.id for lesson in tutor.LESSONS if not solution_for(lesson.id)]
    assert missing == []


@pytest.mark.parametrize("lesson", tutor.LESSONS, ids=[l.id for l in tutor.LESSONS])
def test_the_solution_passes_the_lessons_own_checks(lesson):
    ok, detail = tutor.check_answer(lesson.id, solution_for(lesson.id))
    assert ok, detail


def test_the_solved_example_is_shown_only_when_asked():
    tutor_path._TUTORS.clear()
    default = tutor_path.reply_for("عايز درس برمجة بايثون", "solution-demo")
    assert "مثال محلول" not in default
    asked = tutor_path.reply_for("وريني الحل", "solution-demo")
    assert "مثال محلول" in asked
    assert solution_for(tutor.LESSONS[0].id).strip().splitlines()[0] in asked
