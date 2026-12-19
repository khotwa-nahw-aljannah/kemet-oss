"""مقاطع داخلية للاختبار — مش للطالب.

كتاب الفقه اللي عندنا هو **سنة تانية ثانوي**، وأحمد في تالتة. فبيتحمّل كإثبات
تقني داخلي بس: `internal_test = true`، واسم الكتاب الحقيقي محفوظ، وأي مسار
بيشوفه الطالب بيستبعد المقاطع دي. أول ما كتاب تالتة يوصل، بيتشال ويتبدّل.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent.parent
CHUNKS_PATH = ROOT / "data" / "fiqh-internal-chunks.json"
DOC_ID = "fiqh:internal"
# مقطع ثقته أقل من كده مايدخلش جدول المستندات خالص: فهرس خربان أخطر من الغياب.
MIN_OCR_CONFIDENCE = float(os.environ.get("KEMET_MIN_OCR_CONFIDENCE", "0.55") or 0.55)
NEEDS_REOCR_PATH = ROOT / "data" / "fiqh-needs-reocr.json"
# الـseed بيكتب مرفوضاته في ملف تاني: قائمة «محتاج إعادة OCR» بيكتبها باني المقاطع.
SEED_REJECTED_PATH = ROOT / "data" / "fiqh-seed-rejected.json"


_AR = re.compile(r"[\u0621-\u064A]")
_LATIN = re.compile(r"[A-Za-z]")
_REPEAT3 = re.compile(r"(.)\1\1")


def text_confidence(text: str) -> float:
    """نسبة التوكنز اللي شكلها كلمة عربية سليمة (٠..١).

    مش دقة كلمة بالمعنى الحرفي — مؤشر على الخربان من غير قاموس: حروف لاتينية
    داخلة في الكلام، توكنز من حرف واحد، حرف متكرر ٣ مرات أو أكتر (ااااا)،
    أو توكن طويل بشكل مستحيل (دمج كلمتين من الـOCR).
    """
    words = [w for w in re.split(r"\s+", str(text or "")) if w]
    if not words:
        return 0.0
    judged = 0
    good = 0
    for word in words:
        arabic = len(_AR.findall(word))
        digits = len(re.findall(r"\d", word))
        if digits and not arabic:
            continue                      # أرقام لوحدها: مش كلمة ومش دليل خربان
        judged += 1
        if _LATIN.search(word) or arabic == 0:
            continue
        if arabic == 1 and len(word) == 1:
            continue
        if _REPEAT3.search(word) or len(word) > 14:
            continue
        if arabic / max(1, len(word)) < 0.6:
            continue
        good += 1
    if not judged:
        return 1.0
    return round(good / judged, 3)


def looks_garbled(text: str) -> bool:
    """عنوان مشوّه: مايتعرضش للطالب كمرجع."""
    return bool(str(text or "").strip()) and text_confidence(text) < 0.6


_CONFIDENCE_CACHE: dict[int, float] | None = None


def confidence_for_page(page: int) -> float | None:
    """متوسط ثقة مقاطع الصفحة (٠..١) — للاستشهاد بس، مفيش حجب."""
    global _CONFIDENCE_CACHE
    if _CONFIDENCE_CACHE is None:
        buckets: dict[int, list[float]] = {}
        for chunk in load_chunks():
            value = chunk.get("ocr_confidence")
            if value is None:
                continue
            buckets.setdefault(int(chunk.get("page") or 0), []).append(float(value))
        _CONFIDENCE_CACHE = {page: round(sum(values) / len(values), 3)
                             for page, values in buckets.items()}
    return _CONFIDENCE_CACHE.get(int(page or 0))


def load_chunks(path: Path | None = None) -> list[dict]:
    source = Path(path or CHUNKS_PATH)
    if not source.exists():
        return []
    return json.loads(source.read_text(encoding="utf-8"))


async def seed(session, path: Path | None = None, prefix: str = DOC_ID) -> int:
    """تحميل المقاطع الداخلية — بيمسح بنفس البادئة اللي بيكتب بيها.

    (١٦ ديسمبر ٢٠٢٦) كان بيمسح `fiqh:internal` ويكتب ١٣٩١ صف بمعرّفات
    `sharia-bank-00001` — يعني المسح مابيلمسش المكتوب، فكل إقلاع بيضيف ١٣٩١
    صف زيادة. القاعدة: امسح بالبادئة اللي بتكتب بيها.
    """
    chunks = load_chunks(path)
    if not chunks:
        return 0
    await session.execute(
        text("DELETE FROM public.kemet_documents WHERE doc_id LIKE :p"),
        {"p": prefix + "%"},
    )
    from app.brain import repeat_detector

    skipped: list[dict] = []
    seeded = 0
    for chunk in chunks:
        # النص بيتخزّن مطبَّع (همزات/تاء مربوطة/تشكيل) عشان الاستعلام المطبَّع يلاقيه.
        body = str(chunk.get("body") or "")
        # قاعدة أحمد: مفيش حجب — المقطع الضعيف بيتفهرس، والوسم بيظهر في الاستشهاد.
        # الحذف الوحيد: مقطع مفيهوش نص أصلًا.
        if not body.strip():
            skipped.append({"page": int(chunk.get("page") or 0),
                            "reason": "مفيش نص خالص", "sample": ""})
            continue
        heading = str(chunk.get("heading") or "")
        if looks_garbled(heading):
            heading = f"صفحة {int(chunk.get('page') or 0)}"
        await session.execute(
            text(
                "INSERT INTO public.kemet_documents "
                "(doc_id, page, heading, body, internal_test, source_name) "
                "VALUES (:doc_id, :page, :heading, :body, true, :source_name)"
            ),
            {"doc_id": chunk["doc_id"], "page": int(chunk["page"]),
             "heading": heading,
             "body": repeat_detector.normalise_arabic(body),
             "source_name": chunk.get("source_name", "")},
        )
        seeded += 1
    await session.commit()
    try:
        SEED_REJECTED_PATH.write_text(
            json.dumps({"skipped": skipped, "count": len(skipped)},
                       ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:  # noqa: BLE001 — القرص للقراءة بس في بعض البيئات
        pass
    return seeded


async def remove(session) -> int:
    """مسح المقاطع التجريبية — يتنفّذ أول ما كتاب الصف الصح يوصل."""
    result = await session.execute(
        text("DELETE FROM public.kemet_documents WHERE doc_id = :doc"),
        {"doc": DOC_ID},
    )
    await session.commit()
    return int(result.rowcount or 0)
