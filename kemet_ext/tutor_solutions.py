"""حل مرجعي لكل درس، متحقق بتشغيل فحوص الدرس نفسه.

كل حل هنا عدّى `tutor.check_answer(lesson_id, code)` — والاختبار
`tests/test_tutor_solutions.py` بيعيد التشغيل ده على الدروس الـ٢٤ كلها، فأي حل
بيتغيّر أو درس بيتغير فحوصه بيتكشف فورًا. الحل ده **مثال** بيتعرض للطالب بعد ما
يخلص الدرس (أو لو طلب يشوف مثال)، مش بديل إنه يكتب كوده.
"""
from __future__ import annotations

SOLUTIONS: dict[str, str] = {
"py-01": "def greet(name):\n    return f'أهلاً يا {name}'\n",
"py-02": "def sign(n):\n    if n > 0:\n        return 'موجب'\n    if n < 0:\n        return 'سالب'\n    return 'صفر'\n",
"py-03": "def total(numbers):\n    s = 0\n    for n in numbers:\n        s = s + n\n    return s\n",
"py-04": "def is_even(n):\n    return n % 2 == 0\n\n\ndef count_even(numbers):\n    c = 0\n    for n in numbers:\n        if is_even(n):\n            c = c + 1\n    return c\n",
"py-05": "def counts(words):\n    d = {}\n    for w in words:\n        d[w] = d.get(w, 0) + 1\n    return d\n",
"py-06": "def squares(numbers):\n    return [n * n for n in numbers]\n",
"py-07": "def longest(words):\n    best = ''\n    for w in words:\n        if len(w) > len(best):\n            best = w\n    return best\n",
"py-08": "class Counter:\n    def __init__(self):\n        self._total = 0\n\n    def add(self, n):\n        self._total = self._total + n\n\n    def value(self):\n        return self._total\n",
"py-09": "def count_words(words):\n    d = {}\n    for w in words:\n        d[w] = d.get(w, 0) + 1\n    return d\n",
"py-10": "def has_duplicate(numbers):\n    seen = set()\n    for n in numbers:\n        if n in seen:\n            return True\n        seen.add(n)\n    return False\n",
"py-11": "def evens(numbers):\n    return [n for n in numbers if n % 2 == 0]\n",
"py-12": "def safe_int(text, default):\n    try:\n        return int(text)\n    except (TypeError, ValueError):\n        return default\n",
"py-13": "def words_count(text):\n    return len(text.split())\n",
"py-14": "def by_length(words):\n    return sorted(words, key=len)\n",
"py-15": "def lengths(words):\n    return {w: len(w) for w in words}\n",
"py-16": "def half(n):\n    if n < 0:\n        raise ValueError('الرقم سالب')\n    return n / 2\n",
"py-17": "def countdown(n):\n    out = []\n    while n >= 1:\n        out.append(n)\n        n = n - 1\n    return out\n",
"py-18": "def initials(name):\n    return ''.join(w[0] for w in name.split()).upper()\n",
"py-19": "def unique_sorted(items):\n    return sorted(set(items))\n",
"py-20": "def min_max(numbers):\n    if not numbers:\n        return None\n    return (min(numbers), max(numbers))\n",
"py-21": "def group_by_length(words):\n    d = {}\n    for w in words:\n        d.setdefault(len(w), []).append(w)\n    return d\n",
"py-22": "def fact(n):\n    if n == 0:\n        return 1\n    return n * fact(n - 1)\n",
"py-23": "def by_score(students):\n    return sorted(students, key=lambda s: (-s[1], s[0]))\n",
"py-24": "def parse_age(text):\n    try:\n        age = int(text)\n    except (TypeError, ValueError):\n        raise ValueError('عمر غير صالح')\n    if age < 0:\n        raise ValueError('عمر غير صالح')\n    return age\n",
}


def solution_for(lesson_id: str) -> str:
    """الحل المرجعي للدرس، أو نص فاضي لو مفيش."""
    return SOLUTIONS.get(lesson_id, "")

