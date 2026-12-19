"""دفتر الحصص اليومي: كل مزوّد له سقف طلبات في اليوم، والسقف بيتحاسب في مكان واحد.

المشكلة: المزوّدين المجانيين عندهم حدود يومية (Groq وGemini وغيرهما)، ولما الحد
يخلص الطلب بيرجع خطأ بدل ما ينتقل لمزوّد تاني — أو أسوأ، بنحرق الحد كله على
إعادة محاولات.

الحل: جدول واحد بمفتاح (provider, day) فيه العدّاد، وفحص واحد قبل بناء سلسلة
المزوّدين بيشيل اللي خلص سقفه، وزيادة واحدة عند كل محاولة فعلية.

السقف من `KEMET_PROVIDER_DAILY_CAP` (افتراضي ٨٠٠ في اليوم لكل مزوّد).
"""

from __future__ import annotations

import os

from sqlalchemy import text

DEFAULT_CAP = 800


def cap_from_env() -> int:
    raw = os.environ.get("KEMET_PROVIDER_DAILY_CAP", "").strip()
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_CAP
    return value if value > 0 else DEFAULT_CAP


async def usage(session) -> dict[str, int]:
    """استهلاك النهارده لكل مزوّد."""
    rows = await session.execute(
        text(
            "SELECT provider, used FROM public.kemet_provider_usage "
            "WHERE day = CURRENT_DATE"
        )
    )
    return {row[0]: int(row[1]) for row in rows}


async def note_source(session, provider: str, cap_source: str) -> None:
    """يسجل مصدر السقف من غير ما يزوّد العدّاد (مثال: قاطع الدائرة اتقفل)."""
    await session.execute(
        text(
            "INSERT INTO public.kemet_provider_usage "
            "(provider, day, used, updated_at, cap_source) "
            "VALUES (:provider, CURRENT_DATE, 0, now(), :cap_source) "
            "ON CONFLICT (provider, day) DO UPDATE "
            "SET cap_source = :cap_source, updated_at = now()"
        ),
        {"provider": provider, "cap_source": cap_source},
    )
    await session.commit()


def cap_for(entry, ceiling: int | None = None) -> tuple[int, str]:
    """السقف الفعلي ومصدره: min(المعلن أو بروفايل متحفظ، الحاجز التشغيلي).

    الحاجز التشغيلي **سقف** مش بديل: مزوّد معلن ٨٠٠ مابياخدش اليوم كله لو
    حاجزنا ٢٠٠. والمصدر بيتسجل مع كل صف عشان نفرّق بين حيطة حصة حقيقية
    وإعداداتنا.
    """
    from app import provider_limits, rate_governor

    limit = ceiling if ceiling is not None else cap_from_env()
    key = getattr(entry, "key", "")
    model = getattr(entry, "model", "")
    declared = provider_limits.rpd(key, model)
    if declared:
        effective = min(int(declared), int(limit))
        if effective != int(declared):
            return effective, "ceiling"
        # المصدر من الملف نفسه: horde سقفه حارس محلي مش رقم معلن من المزوّد،
        # ولازم يتقرا كده في /health بدل ما يبان «معلن».
        # (١٨ ديسمبر ٢٠٢٦)
        state = str(provider_limits.limit_for(key, model).get("state") or "declared")
        return effective, state
    effective = min(int(rate_governor.CONSERVATIVE["rpd"]), int(limit))
    # لما حاجزنا التشغيلي يبقى هو الأضيق (أو مساوي للبروفايل المتحفظ) المصدر
    # «ceiling»: الرقم ده اختيارنا مش رقم المزوّد المعلن.
    source = "ceiling" if int(limit) <= int(rate_governor.CONSERVATIVE["rpd"]) else "conservative"
    return effective, source


async def filter_chain(session, chain: list, cap: int | None = None) -> list:
    """السلسلة من غير المزوّدين اللي خلص سقفهم النهارده.

    السقف لكل مزوّد من ملف الحدود (declared)، وإلا الحاجز التشغيلي.
    """
    try:
        spent = await usage(session)
    except Exception:  # noqa: BLE001 — دفتر الحصص وقع؟ منوقفش الشات بسببه
        return list(chain)
    return [entry for entry in chain
            if spent.get(entry.key, 0) < cap_for(entry, cap)[0]]


async def reserve_vision(session, entry, *, skip: bool = False) -> bool:
    """يحجز مكان قراءة صورة قبل ما الطلب يروح للمزوّد.

    السقف افتراضيًا ٤٠ قراءة في اليوم للمزوّد (بيتظبط بـ
    `KEMET_VISION_DAILY_CAP`)، وهو عدّاد مشترك بين كل الحسابات لأن الحصة
    نفسها مشتركة. حسابات الاختبار بتتخطى العدّاد: تجاربنا ما تاكلش حصة
    الطالب (١٨ ديسمبر ٢٠٢٦ — قياس حي: تجارب QA خدت الـ٨ قراءات كلها).
    """
    if skip:
        return True
    cap, _ = cap_for(entry)
    if (await usage(session)).get(entry.key, 0) >= cap:
        return False
    key = f"vision:{entry.key}"
    try:
        limit = int(os.environ.get("KEMET_VISION_DAILY_CAP", "") or 40)
    except ValueError:
        limit = 40
    limit = max(0, min(200, limit))
    if not limit:
        return False
    row = await session.execute(text(
        "INSERT INTO public.kemet_provider_usage (provider, day, used, updated_at, cap_source) "
        "VALUES (:provider, CURRENT_DATE, 1, now(), 'vision-ceiling') "
        "ON CONFLICT (provider, day) DO UPDATE SET used = kemet_provider_usage.used + 1, "
        "    updated_at = now() "
        "WHERE kemet_provider_usage.used < :limit RETURNING used"
    ), {"provider": key, "limit": limit})
    accepted = row.scalar_one_or_none() is not None
    await session.commit()
    return accepted


async def consume(session, provider: str, cap_source: str = "") -> int:
    """يزوّد عدّاد المزوّد النهارده بواحد، ويسجل مصدر السقف، ويرجّع العدد الجديد."""
    row = await session.execute(
        text(
            "INSERT INTO public.kemet_provider_usage "
            "(provider, day, used, updated_at, cap_source) "
            "VALUES (:provider, CURRENT_DATE, 1, now(), :cap_source) "
            "ON CONFLICT (provider, day) DO UPDATE "
            "SET used = public.kemet_provider_usage.used + 1, updated_at = now(), "
            "    cap_source = CASE WHEN :cap_source = '' "
            "        THEN public.kemet_provider_usage.cap_source ELSE :cap_source END "
            "RETURNING used"
        ),
        {"provider": provider, "cap_source": cap_source},
    )
    await session.commit()
    return int(row.scalar_one())
