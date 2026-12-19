"""اختيار الموديل حسب نوع السؤال.

١٦ ديسمبر ٢٠٢٦: سعر الخرج في llama-3.1-8b-fp8-fast ٣٤٬٨٦٨ نيورون/M مقابل
٢٩٠٬٩٠٩ في qwen3.8-27b — يعني العادي على llama أرخص ~٨ أضعاف. qwen بيتحجز
للسؤال اللي محتاج استدلال (حساب، برهان، كود، لغز).
"""

from __future__ import annotations

import os
import re

FAST_MODEL = os.environ.get("KEMET_CF_MODEL") or "@cf/meta/llama-3.1-8b-instruct-fp8-fast"
HARD_MODEL = os.environ.get("KEMET_CF_HARD_MODEL") or "@cf/qwen/qwen3.8-27b"

_HARD_WORDS = (
    "رياضيات", "احسب", "احسبلي", "معادلة", "برهن", "أثبت", "اثبت", "اشتق",
    "تكامل", "نسبة", "كسر", "جذر", "لوغاريتم", "مصفوفة", "هندسة", "زاوية",
    "كود", "برمجة", "خوارزمية", "دالة", "لغز", "استنتج", "استنتاج", "ليه",
    "علل", "فسّر", "فسر", "قارن",
)
_MATHY = re.compile(r"[0-9٠-٩]\s*[-+×÷*/^=]\s*[0-9٠-٩]")


def is_hard(text: str) -> bool:
    """السؤال محتاج استدلال؟ (بيتبعت لـqwen بدل llama)"""
    body = str(text or "")
    if _MATHY.search(body):
        return True
    return any(word in body for word in _HARD_WORDS)


def pick(text: str) -> str:
    return HARD_MODEL if is_hard(text) else FAST_MODEL
