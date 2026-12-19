"""حدود المزوّدين كبيانات: ملف واحد، كل رقم معاه مصدره وتاريخه وحالته.

المشكلة: الأرقام كانت هتتحط في الكود من الذاكرة (زي «جيميناي ~٢٠ طلب/يوم»)،
وده رقم مش موجود في صفحة جوجل أصلًا. الصفحة بتقول الحدود لكل مشروع ولازم
تتقرا من AI Studio.

القاعدة هنا:
- `declared` = رقم مقروء من صفحة المزوّد النهارده.
- `observed` = رقم مقروء من هيدرز الحدود أو جسم 429 وقت التشغيل.
- `unpublished` = المزوّد مابيعلنش الرقم → بنسيبه None وممنوع نخمّنه.

التعديل التلقائي نازل بس (decrease-only × ٠٫٨): لو شفنا 429 بننزل السقف،
وممنوع نرفعه من نفسنا — الرفع محتاج تعديل مؤرخ بإيد.

الملف JSON مش YAML عن قصد: PyYAML مش في requirements، وزيادة dependency
على السيرفر بتخاطر بتشغيل التطبيق كله.
"""

from __future__ import annotations

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "provider_limits.json"

UNKNOWN = {"rpd": None, "rpm": None, "tpm": None, "state": "unknown"}
FLOOR = 5          # أقل سقف نقبل نوصل له بالتعديل التلقائي
SHRINK = 0.8       # التعديل التلقائي بينزل بـ٢٠٪


def load(path: Path | None = None) -> dict:
    """الملف لو موجود؛ لو مش موجود بنرجّع فاضي بدل ما نوقع التطبيق."""
    try:
        with open(path or CONFIG_PATH, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return {"providers": {}}


def limit_for(provider: str, model: str, path: Path | None = None) -> dict:
    """حدود (مزوّد، موديل) من الملف، وإلا قيم مجهولة."""
    data = load(path)
    entry = (data.get("providers", {}).get(provider) or {}).get("models", {}).get(model)
    if not entry:
        return dict(UNKNOWN)
    merged = dict(UNKNOWN)
    merged.update(entry)
    return merged


def rpd(provider: str, model: str, path: Path | None = None) -> int | None:
    """سقف الطلبات اليومي المعلن، أو None لو مش معلن."""
    value = limit_for(provider, model, path).get("rpd")
    return int(value) if isinstance(value, int) else None


def rpm(provider: str, model: str, path: Path | None = None) -> int | None:
    value = limit_for(provider, model, path).get("rpm")
    return int(value) if isinstance(value, int) else None


def decrease_only(current: int | None, observed: int | None) -> int | None:
    """السقف الجديد بعد ملاحظة 429: ينزل بس، ومابينزلش تحت الأرضية."""
    if not observed or observed <= 0:
        return current
    candidate = max(FLOOR, int(observed * SHRINK))
    if current is None:
        return candidate
    return min(current, candidate)


def summarise(path: Path | None = None) -> dict:
    """ملخص للعرض: كل مزوّد وموديل وحالته ومصدره."""
    data = load(path)
    rows = []
    for provider, block in (data.get("providers") or {}).items():
        for model, entry in (block.get("models") or {}).items():
            rows.append({
                "provider": provider,
                "model": model,
                "state": entry.get("state", "unknown"),
                "rpd": entry.get("rpd"),
                "rpm": entry.get("rpm"),
                "source": block.get("source", ""),
                "verified_on": entry.get("verified_on", ""),
            })
    return {"verified_on": data.get("verified_on", ""), "rows": rows}
