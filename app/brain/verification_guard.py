"""مراجع التحقق عند نفاد الحصة (حصاد ChatGPT #2613).

المشكلة: النظام يقول «راجعت/تحققت» وهو ماعملش مراجعة تانية أصلًا لأن الحصة أو
المزوّد رفض. الحل: لو الرد بيدّعي تحقق ومفيش مرور تحقق فعلي، بنقول الحقيقة.
"""
from __future__ import annotations

CLAIMS = ("راجعت", "مراجعة تانية", "تحققت", "دققت", "اتأكدت", "تأكدت",
          "جربت أكتر من مرة", "راجعت الرد")


def claims_verification(reply: str) -> bool:
    body = str(reply or "")
    return any(word in body for word in CLAIMS)


def honest_note(reply: str, *, verified_passes: int) -> str:
    """ملاحظة صريحة — فاضية لو الرد مابيدّعيش تحقق أو التحقق حصل فعلًا."""
    if int(verified_passes or 0) > 0:
        return ""
    if not claims_verification(reply):
        return ""
    return ("مفيش مراجعة تانية اتعملت فعلًا للرد ده (مفيش طلبات متاحة) — "
            "اللي فوق جواب واحد مش متحقق منه تاني.")
