"""سقف إدخال الدور + شرطية الذاكرة.

١٦ ديسمبر ٢٠٢٦: ١٠٬٠٠٠ نيورون/يوم خلصت في ~١٥ دور مسند. الإدخال الحقيقي
~١٤٬٠٠٠ توكن/دور، ورسالة النظام لوحدها ٦٣٣ توكن (٤١٪ من المتقاس).
القاعدة: سقف صريح في الكود، مش أمل إن السياق يفضل صغير.
"""

from __future__ import annotations

import os

from app import user_budget

# سقف إدخال الدور. فوق كده بنقصّ ونقول إننا قصّينا.
MAX_PROMPT_TOKENS = int(os.environ.get("KEMET_MAX_PROMPT_TOKENS", "3500") or 3500)

# سقف بلوك نتايج البحث لوحده: النتايج بتوصل كاملة من غير سقف، وده أكبر جزء
# في البرومبت مش مربوط بحاجة. (١٩ ديسمبر ٢٠٢٦)
MAX_SEARCH_BLOCK_TOKENS = int(
    os.environ.get("KEMET_MAX_SEARCH_BLOCK_TOKENS", "1200") or 1200
)


CUT_MARK = "… (اتقصّ عشان الحصة)"

# كلمات بتخلي الذاكرة والعلاقات لازمة. غير كده مش بنبعتهم كل دور.
_PERSONAL = (
    "أنا", "انا", "عندي", "معايا", "امتحاني", "امتحان", "درجاتي", "درجتي",
    "مذاكرتي", "مذاكرة", "خطتي", "خطة", "جدولي", "مدرستي", "مدرستنا",
    "سنتي", "الصف", "الثانوية", "الأزهر", "الازهر", "أهلي", "صحابي",
    "اسمي", "عمري", "مواعيدي", "واجب", "واجبي", "تقدمي", "مستواي",
)


def needs_personal_context(text: str) -> bool:
    """السؤال عن صاحب الحساب نفسه؟ (سؤال عن الكتاب مش محتاج ذاكرة)."""
    body = str(text or "")
    return any(word in body for word in _PERSONAL)


def cap(text: str, max_tokens: int | None = None) -> str:
    """يقصّ النص من آخره لو عدّى السقف، ويسيب علامة إنه اتقصّ."""
    body = str(text or "")
    limit = MAX_PROMPT_TOKENS if max_tokens is None else int(max_tokens)
    if limit <= 0 or user_budget.prompt_tokens(body) <= limit:
        return body
    # تقدير: التوكنز بتزيد مع الحروف، فنقصّ بنسبة الزيادة + هامش.
    keep = int(len(body) * limit / max(1, user_budget.prompt_tokens(body)))
    while keep > 0 and user_budget.prompt_tokens(body[:keep] + CUT_MARK) > limit:
        keep = int(keep * 0.95)
    return (body[:keep].rstrip() + CUT_MARK) if keep > 0 else CUT_MARK
