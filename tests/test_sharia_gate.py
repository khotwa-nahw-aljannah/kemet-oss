"""بوابة المواد الشرعية: مفيش رد من معرفة الموديل في الفقه والحديث والتفسير."""
from __future__ import annotations

import pytest

from app.brain import sharia_gate


def test_fiqh_question_without_a_source_is_blocked():
    verdict = sharia_gate.verdict("أنواع العصبات النسبية")
    assert verdict["religious"] is True
    assert verdict["grounded"] is False
    assert verdict["blocked"] is True


def test_fiqh_question_with_a_relevant_source_passes():
    verdict = sharia_gate.verdict("أنواع العصبات النسبية", [{
        "subject": "الفقه", "page": 12,
        "text": "العصبات النسبية ثلاثة أنواع: عصبة بنفسه وعصبة بغيره وعصبة مع غيره"}])
    assert verdict["blocked"] is False
    assert verdict["grounded"] is True


def test_sources_that_do_not_match_the_question_are_not_grounding():
    """مقطع رجع من البحث بس مالوش علاقة = مش مصدر للسؤال ده."""
    verdict = sharia_gate.verdict("أنواع العصبات النسبية", [{
        "subject": "الفقه", "text": "ما أنواع الشركة ؟ الشركة في الحج والدم"}])
    assert verdict["grounded"] is False
    assert verdict["blocked"] is True


def test_a_curriculum_subject_marks_the_question_religious_even_with_plain_words():
    verdict = sharia_gate.verdict("اذكر التقسيم", [{"subject": "الفرائض"}])
    assert verdict["religious"] is True


@pytest.mark.parametrize("question", [
    "احسب النسبة بين معامل الحد الخامس ومعامل الحد الرابع",
    "اشرح درس الكيمياء عن التركيب الإلكتروني",
    "ما الفرق بين الحال والتمييز",
])
def test_non_religious_questions_are_not_blocked(question):
    verdict = sharia_gate.verdict(question)
    assert verdict["religious"] is False
    assert verdict["blocked"] is False


@pytest.mark.parametrize("question", [
    "ما حكم صلاة المسافر؟",
    "كم نصاب الزكاة؟",
    "ما هو الوضوء",
    "اذكر أنواع الميراث",
])
def test_religious_questions_are_detected(question):
    assert sharia_gate.verdict(question)["religious"] is True


def test_the_blocked_reply_is_honest_and_points_to_a_source():
    """الرد الشرعي المسدود: مفيش تخمين، ومفيش وعد مش قادرين ننفذه، ومصدرين
    بأسماء نطاقاتهم.

    السؤال بيتسجل في `pending_questions` في صمت؛ الرد نفسه ماكانش لازم يقول
    «سجلته وأرجعلك فيه» لأن كيميت ماعندهوش آلية يرجع بيها للسؤال بعدين.
    """
    reply = sharia_gate.UNSOURCED_REPLY

    assert "مش هخمّن" in reply
    assert "بصيغة تانية" in reply
    assert "dar-alifta.org" in reply and "islamweb.net" in reply
    for promise in ("سجلته", "أرجعلك", "مش متأكد من دي"):
        assert promise not in reply
