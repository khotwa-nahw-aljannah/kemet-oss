from kemet_ext.tutor import LESSONS, Tutor, check_answer, get_lesson

GOOD = {
    "py-01": "def greet(name):\n    return f'أهلاً يا {name}'\n",
    "py-02": "def sign(n):\n    if n > 0:\n        return 'موجب'\n    if n < 0:\n        return 'سالب'\n    return 'صفر'\n",
    "py-03": "def total(numbers):\n    return sum(numbers)\n",
    "py-04": "def is_even(n):\n    return n % 2 == 0\n\ndef count_even(numbers):\n    return len([n for n in numbers if is_even(n)])\n",
    "py-05": "def counts(words):\n    out = {}\n    for w in words:\n        out[w] = out.get(w, 0) + 1\n    return out\n",
    "py-06": "def squares(numbers):\n    return [n * n for n in numbers]\n",
    "py-07": "def longest(words):\n    if not words:\n        return ''\n    best = words[0]\n    for w in words:\n        if len(w) > len(best):\n            best = w\n    return best\n",
    "py-08": "class Counter:\n    def __init__(self):\n        self.total = 0\n    def add(self, n):\n        self.total += n\n    def value(self):\n        return self.total\n",
    "py-09": "def count_words(words):\n    out = {}\n    for w in words:\n        out[w] = out.get(w, 0) + 1\n    return out\n",
    "py-10": "def has_duplicate(numbers):\n    return len(numbers) != len(set(numbers))\n",
    "py-11": "def evens(numbers):\n    return [n for n in numbers if n % 2 == 0]\n",
    "py-12": "def safe_int(text, default):\n    try:\n        return int(text)\n    except ValueError:\n        return default\n",
    "py-13": "def words_count(text):\n    return len(text.split())\n",
    "py-14": "def by_length(words):\n    return sorted(words, key=len)\n",
    "py-15": "def lengths(words):\n    return {w: len(w) for w in words}\n",
    "py-16": "def half(n):\n    if n < 0:\n        raise ValueError('negative')\n    return n / 2\n",
    "py-17": "def countdown(n):\n    out = []\n    while n >= 1:\n        out.append(n)\n        n -= 1\n    return out\n",
    "py-18": "def initials(name):\n    return ''.join(w[0] for w in name.split()).upper()\n",
    "py-19": "def unique_sorted(items):\n    return sorted(set(items))\n",
    "py-20": "def min_max(numbers):\n    if not numbers:\n        return None\n    return (min(numbers), max(numbers))\n",
    "py-21": "def group_by_length(words):\n    groups = {}\n    for w in words:\n        groups.setdefault(len(w), []).append(w)\n    return groups\n",
    "py-22": "def fact(n):\n    if n == 0:\n        return 1\n    return n * fact(n - 1)\n",
    "py-23": "def by_score(students):\n    return sorted(students, key=lambda s: (-s[1], s[0]))\n",
    "py-24": "def parse_age(text):\n    try:\n        value = int(text)\n    except (TypeError, ValueError):\n        raise ValueError('عمر غير صالح')\n    if value < 0:\n        raise ValueError('عمر غير صالح')\n    return value\n",
}



def test_a_correct_answer_passes():
    ok, detail = check_answer("py-01", GOOD["py-01"])
    assert ok, detail


def test_a_wrong_answer_fails_with_the_real_reason():
    ok, detail = check_answer("py-01", "def greet(name):\n    return 'أهلاً'\n")
    assert not ok and "AssertionError" in detail


def test_an_empty_answer_is_refused_without_running():
    ok, detail = check_answer("py-01", "   ")
    assert not ok and detail == "مفيش كود"


def test_an_infinite_loop_is_stopped():
    ok, detail = check_answer("py-02", "while True:\n    pass\n", timeout=1.0)
    assert not ok and "وقت أطول" in detail


def test_every_lesson_passes_with_a_known_good_answer():
    for lesson in LESSONS:
        ok, detail = check_answer(lesson.id, GOOD[lesson.id])
        assert ok, (lesson.id, detail)


def test_a_beginner_starts_at_the_first_lesson():
    assert Tutor().next_lesson().id == "py-01"


def test_placement_skips_what_the_learner_already_knows():
    tutor = Tutor()
    placement = tutor.place({"py-08": GOOD["py-08"]})
    assert placement["passed"] == ["py-08"]
    # classes need dictionaries and lists, so both are credited
    assert "py-05" in tutor.progress.passed and "py-03" in tutor.progress.passed
    # What was demonstrated is never offered again; the earliest remaining gap comes next.
    assert tutor.next_lesson().id not in {"py-03", "py-05", "py-08"}


def test_a_failed_probe_leaves_the_learner_at_the_start():
    tutor = Tutor()
    tutor.place({"py-08": "class Counter:\n    pass\n"})
    assert tutor.progress.passed == [] and tutor.next_lesson().id == "py-01"


def test_prerequisites_are_reported_for_a_blocked_lesson():
    tutor = Tutor()
    assert tutor.blocked_by("py-08") == ["py-05"]


def test_the_tutor_advances_and_reports_percent():
    tutor = Tutor()
    first = tutor.next_lesson()
    result = tutor.submit(first.id, GOOD[first.id])
    assert result["passed"] and result["percent"] == round(100 / len(LESSONS))
    assert result["next"] != first.id
    assert first.id in result["mastered"]


def test_a_failed_attempt_keeps_the_lesson_and_offers_the_hint():
    tutor = Tutor()
    lesson = tutor.next_lesson()
    result = tutor.submit(lesson.id, "def greet(name):\n    return ''\n")
    assert not result["passed"] and result["hint"] == lesson.hint
    assert tutor.next_lesson().id == lesson.id


def test_a_learner_can_finish_every_lesson():
    tutor = Tutor()
    for lesson in LESSONS:
        result = tutor.submit(lesson.id, GOOD[lesson.id])
        assert result["passed"], (lesson.id, result["detail"])
    assert tutor.progress.percent == 100


def test_an_unknown_lesson_is_an_error():
    try:
        get_lesson("py-99")
    except KeyError:
        pass
    else:
        raise AssertionError("expected KeyError")
