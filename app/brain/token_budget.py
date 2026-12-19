"""ميزانية رموز البرومبت: التعليمات الزيادة متاكلش سياق السؤال.

المشكلة: مع كل بند جديد بقى بيتحط سطر نظام (مهارات، تلميحات، تصعيد)، ومجموعهم
ممكن يبقى أكبر من السؤال نفسه — فالطلب بيستهلك سياق في تعليمات مش محتاجها.

القاعدة هنا: السؤال بتاع الطالب مايتلمسش أبدًا. التعليمات (رسايل system) هي
اللي بتتقص، وبنبدأ بالأطول، ولحد أرضية صغيرة. التقدير تقدير: مفيش tokenizer
جديد في المشروع، وبنقول كده صريح بدل ما ندّعي دقة.
"""

from __future__ import annotations

import os

DEFAULT_BUDGET = 4000      # تقديري: الحد الأعلى لمجموع التعليمات في الطلب
FLOOR_CHARS = 240          # أقل طول نسيب بيه أي رسالة تعليمات
MARKER = " …"


def estimate_tokens(text: str | None) -> int:
    """تقدير التوكنز حسب نوع الحرف (عربي أغلى من لاتيني) — شوف tokenizer.py.

    التقدير القديم `len/3` كان بيقلّل العربي للنص الضعف تقريبًا.
    """
    from app.brain import tokenizer

    return tokenizer.estimate(text)


def budget_from_env() -> int:
    raw = os.environ.get("KEMET_PROMPT_BUDGET_TOKENS", "").strip()
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_BUDGET
    return value if value > 0 else DEFAULT_BUDGET


def total_tokens(messages: list[dict]) -> int:
    return sum(estimate_tokens(item.get("text")) for item in messages)


def fit(messages: list[dict], budget: int | None = None) -> list[dict]:
    """نفس الرسايل، بس التعليمات الأطول مقصوصة لو المجموع عدّى الميزانية.

    رسايل المستخدم/الموديل مابتتقصّش ولا بتتشال. لو مفيش تعليمات تتقص،
    القايمة بترجع زي ما هي — السؤال أهم من الميزانية.
    """
    limit = budget if budget is not None else budget_from_env()
    result = [dict(item) for item in messages]
    while total_tokens(result) > limit:
        candidate = None
        for item in result:
            if item.get("role") != "system":
                continue
            length = len(str(item.get("text") or ""))
            if length <= FLOOR_CHARS + len(MARKER):
                continue
            if candidate is None or length > len(str(candidate.get("text") or "")):
                candidate = item
        if candidate is None:
            break
        over = total_tokens(result) - limit
        text = str(candidate.get("text") or "")
        keep = max(FLOOR_CHARS, len(text) - over * 3)
        if keep >= len(text):
            keep = len(text) - 1
        trimmed = text[:keep].rstrip() + MARKER
        if len(trimmed) >= len(text):
            # مفيش قص تاني ممكن — بنقف بدل ما ندور في حلقة.
            break
        candidate["text"] = trimmed
        candidate["trimmed"] = True
    return result
