"""سقف الإدخال وشرطية الذاكرة — الأرقام اللي الحصة المجانية بتتقاس بيها."""

from __future__ import annotations

from app import user_budget
from app.brain import identity, prompt_budget


def test_system_message_stayed_under_half_its_old_size():
    # كان ٦٣٣ توكن، والسقف ٣٦٠ كان نص القديم تقريبًا. البرومبت كبر بعدها
    # ببلوكات حقيقية (ملخصات جلسات، دروس، حالة)، فالسقف بقى ٧٠٠ بقرار
    # صاحب الحساب (١٩ ديسمبر ٢٠٢٦) — سقف ضد الانفلات، مش هدف.
    text = identity.system_message()["text"]
    assert user_budget.prompt_tokens(text) <= 700
    for marker in ("أرقام مش كلام", "صحّح بالاسم", "بوابة قبول", "قرار واحد",
                   "سؤال توضيحي", "٨٠٠ كلمة", "مبادرة", "ذاكرتك", "الاستشهاد",
                   "متقولش إنك عملت حاجة ما عملتهاش"):
        assert marker in text


def test_memory_only_for_questions_about_the_student():
    assert not prompt_budget.needs_personal_context("ما أنواع العصبات النسبية؟")
    assert not prompt_budget.needs_personal_context("ما أركان الحج الأربعة؟")
    assert prompt_budget.needs_personal_context("إيه خطتي للمذاكرة بكرة؟")
    assert prompt_budget.needs_personal_context("امتحاني الجاي إمتى؟")


def test_cap_cuts_and_says_it_cut():
    long_text = "سطر في المصدر. " * 900
    assert user_budget.prompt_tokens(long_text) > prompt_budget.MAX_PROMPT_TOKENS
    capped = prompt_budget.cap(long_text)
    assert user_budget.prompt_tokens(capped) <= prompt_budget.MAX_PROMPT_TOKENS
    assert capped.endswith(prompt_budget.CUT_MARK)


def test_cap_leaves_a_short_turn_alone():
    short = "ما أنواع العصبات؟"
    assert prompt_budget.cap(short) == short


# السقف الكلي للمطالبة هو 700، وهذا الاختبار يحمل النص الثابت وحده،
# والهدف هو 400، والنص الحالي 558، لذا يمنع الاختبار أي نمو حتى يُختصر.
def test_the_identity_text_itself_does_not_grow():
    assert user_budget.prompt_tokens(identity.IDENTITY) <= 558
