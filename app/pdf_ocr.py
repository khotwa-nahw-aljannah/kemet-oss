"""قراءة الصفحات المصوّرة — PDF ممسوح ضوئيًا أو صورة جوه مستند.

`app/extract.py` بيقرا **طبقة النص** بس. الملف اللي صفحاته صور (سكانر، أو
تصوير موبايل) بيطلع منه نص فاضي، وكان التطبيق يقول «مفيش نص مقروء» وخلاص.
ده كان النقص الحقيقي في بند «قراءة ملفات حقيقية».

الحل هنا مجاني وبلا حزمة OCR خارجية: الصفحة المصوّرة بنطلّع منها الصورة نفسها
(`pypdf` بيقرا صور الصفحة)، وبعدين نبعت الصورة لمزوّد بيشوف (جيميناي على
الطبقة المجانية — نفس اللي `app/vision.py` بيستخدمه) ونطلب منه يقرا النص
اللي فيها حرفيًا.

قاعدتان:
1. **مفيش تخمين.** لو مفيش مزوّد رؤية متاح، بنرجّع `None` وسطر صريح للمستخدم
   بدل ما نألّف نص من الصورة.
2. **النص المنقول مش ملخّص.** الطلب بيقول اقرا اللي مكتوب زي ما هو، عشان
   الاقتباس والأرقام تفضل زي الأصل.
"""

from __future__ import annotations

import asyncio
import time

from dataclasses import dataclass, field
from typing import Awaitable, Callable, Sequence

from app.local_ocr import OCRRead

# أقصى عدد صفحات مصوّرة بنبعتها في ملف واحد: كل صفحة نداء موديل، والسقف
# بيحمي الحصة المجانية ووقت الرد.
MAX_PAGES = 3
# ميزانية زمنية صلبة: استخراج نص PDF ممسوح بيمشي على الصور واحدة واحدة عبر
# مزوّد رؤية، ومن غير سقف كان بيعدّي مهلة الدور كلها ويرجّع فاضي.
# (١٧ ديسمبر ٢٠٢٦ — تقرير المقارنة: كل سؤال بملف مرفق بيتجاوز ٦٠ ثانية.)
MAX_SECONDS = 12.0

OCR_QUESTION = (
    "اقرأ كل النص المكتوب في الصورة دي واكتبه زي ما هو بالحرف، من غير تعليق "
    "ومن غير تلخيص. حافظ على ترتيب السطور والأرقام والرموز. لو الصورة فيها "
    "جدول اكتبه صفوف. لو مفيش نص مقروء خالص اكتب كلمة: لا شيء."
)

NO_READABLE_TEXT = "لا شيء"

# مفتاح الصورة في PDF ممكن يكون JPEG (DCTDecode) أو PNG (FlateDecode).
_SUFFIX_MIME = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "jp2": "image/jp2",
    "tif": "image/tiff",
    "tiff": "image/tiff",
    "webp": "image/webp",
}

# نوع الـreader: بياخد الصور ويرجّع النص اللي فيها.
Reader = Callable[[Sequence[tuple[str, bytes]]], Awaitable[str | OCRRead]]


@dataclass
class PageImages:
    """صور الصفحات اللي مفيش فيها طبقة نص."""

    pages: int = 0
    images: list[tuple[int, str, bytes]] = field(default_factory=list)
    limited: bool = False

    @property
    def found(self) -> bool:
        return bool(self.images)


def _mime_of(name: str, data: bytes) -> str:
    suffix = (name or "").rsplit(".", 1)[-1].lower() if "." in (name or "") else ""
    if suffix in _SUFFIX_MIME:
        return _SUFFIX_MIME[suffix]
    if data[:2] == b"\xff\xd8":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    return ""


def page_images(data: bytes, *, limit: int = MAX_PAGES,
                skip_pages_with_text: bool = True) -> PageImages:
    """صور الصفحات المصوّرة جوه PDF، بحد أقصى `limit` صورة.

    الصفحة اللي فيها طبقة نص بتتخطّى: نصها اتقرا أصلًا في `extract_pdf`،
    وندفعها لمزوّد الرؤية تاني مكسب مفيش.
    """
    from io import BytesIO

    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    found = PageImages()
    for index, page in enumerate(reader.pages):
        if skip_pages_with_text:
            try:
                if (page.extract_text() or "").strip():
                    continue
            except Exception:  # noqa: BLE001
                pass
        found.pages += 1
        try:
            images = list(page.images)
        except Exception:  # noqa: BLE001 — صورة تالفة ماتوقفش الملف كله
            images = []
        for position, image in enumerate(images):
            payload = bytes(getattr(image, "data", b"") or b"")
            mime = _mime_of(getattr(image, "name", "") or "", payload)
            if not payload or not mime:
                continue
            found.images.append((index, mime, payload))
            if len(found.images) >= limit:
                found.limited = index + 1 < len(reader.pages) or position + 1 < len(images)
                return found
    return found


def _clean(text: str) -> str:
    body = "\n".join(" ".join(line.split()) for line in str(text or "").splitlines() if line.strip())
    if not body:
        return ""
    if body.strip(" .۔") in {NO_READABLE_TEXT, "لا شئ", "لاشيء"}:
        return ""
    return body


def default_reader() -> Reader:
    """Use local OCR for photographed text without a vision API call."""
    from app import local_ocr

    async def read(images: Sequence[tuple[str, bytes]]) -> OCRRead:
        pages = [await local_ocr.read_page(payload) for _, payload in images]
        return OCRRead("\n\n".join(page.text for page in pages if page.text),
                       partial=any(page.partial or not page.text for page in pages))

    return read


async def ocr_images(images: Sequence[tuple[str, bytes]], *,
                     reader: Reader | None = None) -> str:
    """نص الصور، صفحة ورا صفحة. فشل صفحة مايضيّعش اللي قبلها."""
    if not images:
        return ""
    read = reader if reader is not None else default_reader()
    if read is None:
        return ""
    parts: list[str] = []
    for mime, payload in images:
        try:
            result = await read([(mime, payload)])
            text = _clean(result.text if isinstance(result, OCRRead) else result)
        except Exception:  # noqa: BLE001 — مزوّد وقع: نكمّل بالباقي
            text = ""
        if text:
            parts.append(text)
    return "\n\n".join(parts)


@dataclass
class ScannedRead:
    text: str = ""
    pages_tried: int = 0
    pages_read: int = 0
    unavailable: bool = False
    partial: bool = False
    local: bool = False
    # وقفنا بميزانية الوقت قبل ما نخلص الصفحات المصوّرة.
    stopped_early: bool = False
    # آخر سبب رفض رجع من مزوّد الرؤية (حصة / موديل / شبكة).
    reason: str = ""

    @property
    def note(self) -> str:
        if self.pages_tried == 0:
            return ""
        if self.stopped_early:
            return ("قريت نص من %d صفحة صور. جزء من الملف ما اتقراش؛ ابعته على صفحات. "
                    "النص ده اللي قدرت أقراه بس." % self.pages_read)
        if self.unavailable:
            lowered = self.reason.lower()
            if ("429" in self.reason or "quota" in lowered
                    or "neuron" in lowered or "allocation" in lowered):
                return ("الملف صفحاته صور، وقراءة الصور محتاجة مزوّد رؤية "
                        "وحصته خلصت لليوم — مش هخمّن اللي مكتوب فيه.")
            return ("الملف صفحاته صور ممسوحة، ومفيش مزوّد بيقرا الصور متاح "
                    "دلوقتي — مش هخمّن اللي مكتوب فيه.")
        if not self.text:
            return (f"جرّبت أقرا {self.pages_tried} صفحة صور بالـOCR "
                    "ومفيش نص واضح فيها.")
        where = " على السيرفر" if self.local else ""
        coverage = ("ده الجزء اللي قدرت أقراه. فيه سطور أو صفحات ما اتقرتش."
                    if self.partial or self.pages_read < self.pages_tried
                    else "ده اللي قدرت أقراه؛ ماقدرش أضمن إن كل السطور اتقرت.")
        return f"قريت نص من {self.pages_read} صفحة صور بالـOCR{where} من {self.pages_tried}. {coverage}"


async def read_scanned_pdf(data: bytes, *, limit: int = MAX_PAGES,
                           reader: Reader | None = None,
                           skip_pages_with_text: bool = True) -> ScannedRead:
    """الصفحات المصوّرة في PDF → نص. بترجّع كمان سطر يقول اتعمل إيه."""
    found = await asyncio.to_thread(page_images, data, limit=limit,
                                    skip_pages_with_text=skip_pages_with_text)
    result = ScannedRead(pages_tried=len(found.images), stopped_early=found.limited)
    if not found.images:
        result.pages_tried = 0
        return result
    read = reader if reader is not None else default_reader()
    if read is None:
        result.unavailable = True
        return result
    parts: list[str] = []
    started = time.monotonic()
    failures = 0
    for _index, mime, payload in found.images:
        if time.monotonic() - started > MAX_SECONDS:
            result.stopped_early = True
            break
        try:
            left = MAX_SECONDS - (time.monotonic() - started)
            page_read = await asyncio.wait_for(read([(mime, payload)]), timeout=left)
            if isinstance(page_read, OCRRead):
                result.local = True
                result.partial = result.partial or page_read.partial
                text = _clean(page_read.text)
            else:
                text = _clean(page_read)
        except asyncio.TimeoutError:
            result.stopped_early = True
            break
        except Exception as exc:  # noqa: BLE001
            text = ""
            failures += 1
            result.reason = str(exc)[:300]
        if text:
            parts.append(text)
            result.pages_read += 1
    # كل الصفحات رجعت رفض من المزوّد: ده «مفيش مزوّد» مش «الصورة فاضية».
    if not parts and failures and failures == result.pages_tried:
        result.unavailable = True
    result.text = "\n\n".join(parts)
    return result
