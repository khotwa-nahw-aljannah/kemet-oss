"""ضغط الصورة قبل الرؤية: أقل بيانات بنفس التفاصيل.

الصورة الأصلية بتتحفظ زي ما هي في التخزين؛ اللي بيتبعت لموديل الرؤية هو النسخة
المضغوطة. الهدف: أقصى ضلع ١٠٢٤، JPEG جودة ٨٠، ميتاداتا مشالة، ولو لسه أكبر من
١.٥ ميجا الجودة تنزل تدريجيًا لحد ٦٠.

لو الضغط مش هيفرق (صورة صغيرة أصلًا) بنرجّع الأصل زي ما هو — مفيش داعي نعيد
ترميز صورة سليمة ونخسر تفاصيل.
"""

from __future__ import annotations

import io

MAX_SIDE = 1024
QUALITY = 80
MIN_QUALITY = 60
MAX_BYTES = int(1.5 * 1024 * 1024)


def _open(data: bytes):
    from PIL import Image

    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def compress(data: bytes, max_side: int = MAX_SIDE, quality: int = QUALITY,
             max_bytes: int = MAX_BYTES) -> tuple[bytes, dict]:
    """يرجّع (البايتات المضغوطة، معلومات قبل/بعد). الأصل لو مفيش فايدة."""
    before = len(data or b"")
    info = {"before": before, "after": before, "quality": quality,
            "skipped": True, "reason": ""}
    if not data:
        info["reason"] = "مفيش بيانات"
        return data, info
    try:
        image = _open(data)
    except Exception:  # noqa: BLE001 — صورة مش قابلة للقراءة: نسيبها زي ما هي
        info["reason"] = "مش صورة قابلة للقراءة"
        return data, info

    from PIL import Image

    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    width, height = image.size
    longest = max(width, height)
    if longest > max_side:
        scale = max_side / float(longest)
        image = image.resize((max(1, int(width * scale)), max(1, int(height * scale))),
                             Image.LANCZOS)
    cleaned = Image.new(image.mode, image.size)
    cleaned.putdata(list(image.getdata()))

    current = quality
    out = b""
    while current >= MIN_QUALITY:
        buffer = io.BytesIO()
        cleaned.save(buffer, format="JPEG", quality=current, optimize=True)
        out = buffer.getvalue()
        if len(out) <= max_bytes:
            break
        current -= 10
    if not out or len(out) >= before:
        info["reason"] = "الضغط مش هيوفّر"
        return data, info
    info.update({"after": len(out), "quality": current, "skipped": False,
                 "reason": "", "size": cleaned.size})
    return out, info


def saved_percent(info: dict) -> float:
    before = info.get("before") or 0
    after = info.get("after") or 0
    if not before:
        return 0.0
    return round(100.0 * (before - after) / before, 1)
