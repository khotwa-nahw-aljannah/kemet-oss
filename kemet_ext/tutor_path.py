"""مسار درس البرمجة في الرد السريع.

المكتبة في `tutor.py` بتعلّم وتصحّح، والملف ده بيعرض الدرس الجاي بالعربي في
رسالة واحدة: العنوان، الفكرة، المطلوب، الكود اللي يبدأ منه، مثال شغال (مدخل ⟶
ناتج) من فحوص الدرس نفسه، وتلميح. التصحيح نفسه حتمي وبيفضل في `tutor.py`.

التقدّم بيتحمّل من `TutorStore` (sqlite) وبيتحفظ فيه، فإعادة تشغيل الخدمة مش
بترجّع الطالب لأول درس. من غير مخزن، التقدّم بيفضل في الذاكرة.
"""
from __future__ import annotations

import re

from . import tutor
from .tutor_progress import TutorStore
from .tutor_solutions import solution_for

# كلمات لازم تكون موجودة عشان الرسالة تبقى طلب درس برمجة، مش أي سؤال دراسة.
_CODE_WORDS = ("برمج", "بايثون", "python", "كود", "code", "دالة")
_LESSON_WORDS = ("درس", "أتعلم", "اتعلم", "تعلمني", "علمني", "أبدأ", "ابدأ", "من الأول", "من الاول")

_TUTORS: dict[str, tutor.Tutor] = {}

# طلب صريح من الطالب إنه يشوف الحل.
_EXAMPLE_WORDS = ("مثال", "الحل", "وريني", "ورّيني")

_ASSERT = re.compile(r"^assert\s+(?P<call>.+?)\s*==\s*(?P<expected>.+)$")


def is_lesson_request(text: str) -> bool:
    low = (text or "").lower()
    return any(word in low for word in _CODE_WORDS) and any(word in low for word in _LESSON_WORDS)


def example_line(lesson: tutor.Lesson) -> str:
    """مثال شغال من فحص الدرس نفسه: المدخل ⟶ الناتج المتوقع."""
    for check in lesson.checks:
        match = _ASSERT.match(check.strip())
        if match:
            return f"{match.group('call')} ⟶ {match.group('expected')}"
    return lesson.checks[0] if lesson.checks else ""


def wants_example(text: str) -> bool:
    """الطالب طلب المثال/الحل صراحة."""
    low = (text or "").lower()
    return any(word in low for word in _EXAMPLE_WORDS)


def solved_block(lesson: tutor.Lesson, *, heading: str) -> list[str]:
    """الحل المرجعي + المثال الشغال، بيتعرضوا بس لما الطالب يطلب أو يعدّي الدرس."""
    solved = solution_for(lesson.id)
    if not solved:
        return []
    lines = ["", f"{heading} (متجرّب على فحوص الدرس):", "```python",
             solved.rstrip("\n"), "```"]
    example = example_line(lesson)
    if example:
        lines += ["", f"مثال شغال: {example}"]
    return lines


def lesson_message(lesson: tutor.Lesson, progress: tutor.Progress,
                   *, show_solution: bool = False) -> str:
    example = example_line(lesson)
    lines = [
        f"درس البرمجة الجاي: {lesson.title}",
        lesson.concept,
        "",
        f"المطلوب: {lesson.prompt}",
        "",
        "الكود اللي تبدأ منه:",
        "```python",
        lesson.starter.rstrip("\n"),
        "```",
    ]
    if show_solution:
        lines += solved_block(lesson, heading="مثال محلول")
    if lesson.hint:
        lines += ["", f"لو وقفت: {lesson.hint}"]
    lines += ["", f"ابعتلي الكود لما تخلص وأنا أفحصه. {progress.headline()}"]
    return "\n".join(lines)


def _machine(person_id: str, store: TutorStore | None) -> tutor.Tutor:
    """آلة الدروس للشخص: من الذاكرة، ومتقدّمها متحمّل من المخزن لو فيه."""
    key = person_id or "anonymous"
    machine = _TUTORS.setdefault(key, tutor.Tutor())
    if store is not None:
        for lesson_id in store.passed():
            if lesson_id not in machine.progress.passed:
                machine.progress.passed.append(lesson_id)
    return machine


def remember(person_id: str, lesson_id: str, store: TutorStore | None) -> None:
    """الدرس عدّى: يتحفظ في المخزن، والرد الجاي بيعرض حله."""
    machine = _TUTORS.setdefault(person_id or "anonymous", tutor.Tutor())
    machine.progress.record(lesson_id, True)
    machine.just_passed = lesson_id
    if store is not None:
        store.record(lesson_id)


def _already_learning(text: str, person_id: str, store: TutorStore | None) -> bool:
    """الرسالة امتداد لدرس شغّال: الطالب طلب مثال/حل، أو قال «الدرس»، وعنده تقدّم."""
    low = (text or "").lower()
    follow_up = wants_example(text) or any(word in low for word in _LESSON_WORDS)
    if not follow_up:
        return False
    machine = _TUTORS.get(person_id or "anonymous")
    # وجود آلة في الذاكرة معناه إنه اتعرّض لدرس قبل كده، فطالب «وريني الحل» بيكمّل.
    in_memory = machine is not None
    stored = bool(store is not None and store.passed())
    return in_memory or stored


def reply_for(text: str, person_id: str = "",
              store: TutorStore | None = None) -> str | None:
    """رد درس البرمجة، أو None لو الرسالة مش طلب درس."""
    if not is_lesson_request(text):
        # طالب جوه الدروس: «وريني الحل» أو «الدرس اللي بعده» بيكمّلوا من غير
        # ما يعيدوا كلمة برمجة، بس لو عنده تقدّم فعلاً.
        if not _already_learning(text, person_id, store):
            return None
    machine = _machine(person_id, store)
    lesson = machine.next_lesson()
    if lesson is None:
        return machine.progress.headline()
    text = lesson_message(lesson, machine.progress,
                          show_solution=wants_example(text))
    just_passed = getattr(machine, "just_passed", None)
    if just_passed:
        machine.just_passed = None
        passed_lesson = tutor.get_lesson(just_passed)
        text += "\n" + "\n".join(
            solved_block(passed_lesson, heading=f"حل الدرس اللي عدّيته: {passed_lesson.title}"))
    return text
