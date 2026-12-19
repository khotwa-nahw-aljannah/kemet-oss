"""وضع القراءة الخفيف والبيانات (gemini batch 07 medium): وضع قراءة خفيف، المحتوى الأوفلاين حسب المادة،
تجميع الطلبات الصغيرة، تقدير استهلاك البيانات، تعارض التعديلات عند عودة الاتصال، اختصار الردود في وضع
التوفير، والتنبيه على شبكة مكلفة.

بنود: ٧٣٠، ٧٣٢، ٧٣٤، ٧٣٧، ٧٣٨، ٧٣٩، ٧٥٧.
"""
from __future__ import annotations

import re

NETWORK_KINDS = ("واي فاي", "بيانات الهاتف", "بيانات محدودة")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _num(value, label: str, lo: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if v < lo:
        raise ValueError(f"{label} غير صالح")
    return v
















def costly_network_alert(network: str, saving_plan: bool = False) -> dict:
    """٧٥٧: تنبيه على بيانات الهاتف مع خيار إيقاف التحميل التلقائي."""
    n = _w(network)
    if n not in NETWORK_KINDS:
        return {"ok": False, "reason": "شبكة غير معروفة", "known": list(NETWORK_KINDS)}
    alert = n != "واي فاي" and bool(saving_plan)
    return {"ok": True, "network": n, "alert": alert,
            "stop_auto_download": alert, "manual_option": True}
