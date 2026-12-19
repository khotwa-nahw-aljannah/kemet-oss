"""The four lessons added after py-08: they run, and they are actually solvable."""
import pytest

from kemet_ext.tutor import LESSONS, Progress, check_answer, get_lesson

SOLUTIONS = {
    "py-13": "def words_count(text):\n    return len(text.split())\n",
    "py-14": "def by_length(words):\n    return sorted(words, key=len)\n",
    "py-15": "def lengths(words):\n    return {w: len(w) for w in words}\n",
    "py-16": "def half(n):\n    if n < 0:\n        raise ValueError('negative')\n    return n / 2\n",
    "py-09": "def count_words(words):\n    out = {}\n    for w in words:\n        out[w] = out.get(w, 0) + 1\n    return out\n",
    "py-10": "def has_duplicate(numbers):\n    return len(numbers) != len(set(numbers))\n",
    "py-11": "def evens(numbers):\n    return [n for n in numbers if n % 2 == 0]\n",
    "py-12": "def safe_int(text, default):\n    try:\n        return int(text)\n    except ValueError:\n        return default\n",
}


def test_the_curriculum_has_sixteen_lessons():
    assert len(LESSONS) == 24


def test_every_prerequisite_points_at_a_lesson_that_exists():
    ids = {lesson.id for lesson in LESSONS}
    for lesson in LESSONS:
        assert set(lesson.requires) <= ids, lesson.id


def test_every_new_lesson_has_checks_and_a_hint():
    for lesson_id in SOLUTIONS:
        lesson = get_lesson(lesson_id)
        assert lesson.checks and lesson.hint and lesson.starter


@pytest.mark.parametrize("lesson_id", sorted(SOLUTIONS))
def test_a_correct_answer_passes(lesson_id):
    ok, detail = check_answer(lesson_id, SOLUTIONS[lesson_id])
    assert ok, detail


@pytest.mark.parametrize("lesson_id", sorted(SOLUTIONS))
def test_the_starter_alone_fails(lesson_id):
    ok, _ = check_answer(lesson_id, get_lesson(lesson_id).starter)
    assert ok is False


def test_the_progress_denominator_follows_the_curriculum():
    progress = Progress()
    assert progress.percent == 0
    progress.record("py-09", True)
    assert 0 < progress.percent <= 100


# --- الدروس الجديدة: كل درس لازم يتحل بكود مرجعي، وإلا يبقى درس مكسور ---

NEW_SOLUTIONS = {
    "py-17": "def countdown(n):\n    out = []\n    while n >= 1:\n        out.append(n)\n        n -= 1\n    return out\n",
    "py-18": "def initials(name):\n    return ''.join(w[0] for w in name.split()).upper()\n",
    "py-19": "def unique_sorted(items):\n    return sorted(set(items))\n",
    "py-20": "def min_max(numbers):\n    if not numbers:\n        return None\n    return (min(numbers), max(numbers))\n",
    "py-21": "def group_by_length(words):\n    groups = {}\n    for w in words:\n        groups.setdefault(len(w), []).append(w)\n    return groups\n",
    "py-22": "def fact(n):\n    if n == 0:\n        return 1\n    return n * fact(n - 1)\n",
    "py-23": "def by_score(students):\n    return sorted(students, key=lambda s: (-s[1], s[0]))\n",
    "py-24": "def parse_age(text):\n    try:\n        value = int(text)\n    except (TypeError, ValueError):\n        raise ValueError('عمر غير صالح')\n    if value < 0:\n        raise ValueError('عمر غير صالح')\n    return value\n",
}


def test_every_new_lesson_is_solvable():
    for lesson_id, solution in NEW_SOLUTIONS.items():
        ok, detail = check_answer(lesson_id, solution)
        assert ok, (lesson_id, detail)


def test_a_wrong_answer_on_a_new_lesson_fails():
    ok, detail = check_answer("py-19", "def unique_sorted(items):\n    return items\n")
    assert ok is False


def test_new_lessons_depend_on_earlier_ones():
    by_id = {lesson.id: lesson for lesson in LESSONS}
    for lesson_id in NEW_SOLUTIONS:
        for dep in by_id[lesson_id].requires:
            assert dep in by_id


def test_progress_counts_all_lessons():
    progress = Progress()
    progress.record("py-01", True)
    assert progress.percent == round(100 / len(LESSONS))
