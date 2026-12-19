"""حارس حصة المزوّد المجانية.

١٦ ديسمبر ٢٠٢٦: Workers AI رد `you have used up your daily free allocation
of 10,000 neurons` — والطالب شاف خط «مش قادر أطلع رد دلوقتي» بعد انتظار
طويل، وكل دور بعده بيعيد نفس المحاولة الفاشلة. المطلوب: (١) الطالب يشوف
كلام مفهوم، (٢) السؤال يتسجل ويترد عليه لما الحصة ترجع، (٣) منعيدش
المحاولة على الفاضي كل دور (تبريد).
"""

from __future__ import annotations

import os
import time

# كلام الطالب — من غير أي تفاصيل تقنية عن المزوّد.
# سطر واحد بالعربي يقول الحقيقة: السعة مستهلكة دلوقتي، مش إن السؤال غلط.
# الطالب محتاج يعرف امتى يرجع، مش بس إن فيه زحمة.
# ١٧ ديسمبر ٢٠٢٦: الميعاد مش واحد لكل مزوّد. حاجزنا التشغيلي
# (kemet_provider_usage) بيتصفّر مع منتصف الليل UTC = ٢ الفجر بتوقيت القاهرة،
# أما حصة جوجل نفسها فبتتصفّر مع منتصف الليل بتوقيت المحيط الهادي =
# ١٠ الصبح بتوقيت القاهرة. السطر بيقول الميعادين بدل ما يوعد بميعاد غلط،
# ومحدش فيهم مخترع: كل واحد مقروء من مصدره.
STUDENT_LINE = ("السعة المجانية خلصت النهاردة — بترجع لوحدها: حصة جوجل "
                "الساعة ١٠ الصبح بتوقيت القاهرة، وحصة المزوّدين التانية "
                "٢ الفجر. وبعدها هتلاقي إجابة. لو مستعجل، جرّب تسأل حد "
                "مدرّس أو تبص في كتابك دلوقتي.")
# سطر الانتظار: الطالب يشوف إننا بندوّر على سعة، مش إن الخدمة واقفة.
# حالة تالتة مختلفة عن الحصة: مفيش مزوّد متظبّط أصلًا. السطر القديم كان
# بيقول «السعة خلصت النهاردة» في الحالتين، وده ادّعاء مش صحيح لما مفيش
# مزوّد متظبّط من الأساس. (١٩ ديسمبر ٢٠٢٦ — قرار الوالد: تلات حالات.)
NO_PROVIDER_LINE = "مفيش مزوّد متاح دلوقتي، جرّب بعد شوية."
WAIT_LINE = "لحظة واحدة، بدوّر على سعة وأرد عليك…"
# أطول انتظار في الطابور قبل ما نقول «مفيش سعة». أقل من سقف الدور (٩٠ث).
QUEUE_WAIT_SECONDS = float(os.environ.get("KEMET_QUEUE_SECONDS", "25") or 25)

PENDING_REASON = "provider_quota"

# أمارات الحصة خلصت. الحروف صغيرة قبل المقارنة.
_QUOTA_MARKERS = (
    "free allocation",
    "neurons",
    "quota",
    "daily limit",
    "exceeded your",
)

_COOLDOWN_SECONDS = float(os.environ.get("KEMET_QUOTA_COOLDOWN_SECONDS", "900") or 900)
_exhausted_until = 0.0


def looks_like_quota(message: str) -> bool:
    text = str(message or "").lower()
    return any(marker in text for marker in _QUOTA_MARKERS)


def mark_exhausted(seconds: float | None = None) -> None:
    global _exhausted_until
    span = _COOLDOWN_SECONDS if seconds is None else float(seconds)
    _exhausted_until = max(_exhausted_until, time.time() + span)


def exhausted() -> bool:
    return time.time() < _exhausted_until


def reset() -> None:
    global _exhausted_until
    _exhausted_until = 0.0
