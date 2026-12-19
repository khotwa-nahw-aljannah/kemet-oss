"""قراءة صفحة الكتاب من صورة: على جهازه، ومفيش رفع.

القاعدة: الصورة عمرها ما بتطلع من الجهاز. لو مفيش محرك قراءة محلي، بنقول
كده بصراحة ونطلب منه يكتب السؤال — مش بنرفع صورته لخدمة خارجية.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


class OcrUnavailable(RuntimeError):
    """مفيش محرك قراءة محلي على الجهاز."""


@dataclass(frozen=True)
class Page:
    text: str
    engine: str
    language: str = "ara"


def engine_available() -> str | None:
    """اسم المحرك المحلي لو موجود."""
    try:
        import pytesseract  # noqa: F401
        return "tesseract"
    except Exception:
        pass
    try:
        import easyocr  # noqa: F401
        return "easyocr"
    except Exception:
        return None


# مفيش استبدال «ى» بـ«ي» هنا: ده بيحرّف نص الكتاب (على ← علي، مستشفى ← مستشفي).
# التطبيع للبحث بس (memory.normalise)، والنص المعروض بيفضل زي ما هو.
ARABIC_FIXES = (
    ("ﻻ", "لا"),
    ("\u200f", ""),
    ("\u200e", ""),
)


def clean_text(text: str) -> str:
    """تنضيف ناتج القراءة: حروف متشابهة ومسافات زيادة."""
    out = text or ""
    for wrong, right in ARABIC_FIXES:
        out = out.replace(wrong, right)
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def read_page(image_bytes: bytes, *, reader=None) -> Page:
    """``reader`` دالة بتاخد الصورة وترجّع نص (بتتحط من الجهاز)."""
    if reader is None:
        engine = engine_available()
        if engine is None:
            raise OcrUnavailable("مفيش محرك قراءة محلي على الجهاز")
        raise OcrUnavailable(f"{engine} متسطّب بس مش موصول بالصورة بعد")
    text = clean_text(reader(image_bytes))
    return Page(text=text, engine="local")


def question_from(text: str) -> str:
    """أول سؤال واضح في الصفحة، للرد عليه."""
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if "?" in line or "؟" in line or line.endswith((":", "：")):
            return line
    return (text or "").strip().splitlines()[0] if (text or "").strip() else ""


def limits() -> dict[str, str]:
    return {
        "device_only": "الصورة بتتقرا على جهازك، وعمرها ما بتطلع لخدمة خارجية.",
        "no_engine": "لو مفيش محرك قراءة محلي، بنقول كده ونطلب منك تكتب السؤال.",
        "quality": "جودة الصورة بتفرق؛ التصوير المايل أو الإضاءة الضعيفة بيقلل الدقة.",
    }
