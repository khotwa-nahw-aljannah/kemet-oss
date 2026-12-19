"""الكتب الكلاسيكية في الذاكرة — مفيش كتابة في Postgres.

١٩ ديسمبر ٢٠٢٦: تحميل ٣٦٠٢ صفحة كتب كلاسيكية في القاعدة مالّى الـvolume
(٤٣٤ ميجا) فوقّع Postgres والخدمة قعدت ساعات. القرار: النص يتقرا من ملفات
المستودع، والفهرس يتبني في الذاكرة مرة واحدة، والقاعدة تفضل للفهارس الصغيرة.

الملفات: `data/classical/*.json` (OpenITI، CC BY-NC-SA 4.0) — نصوص محققة،
مش OCR مبعتر، فالاقتباس منها ينفع.

الاستهلاك: `search(question, k)` بترجّع نفس شكل نتائج `retrieval.search`
(doc_id · page · heading · body · rank · source_name) عشان باقي المسار
مايفرقش بين مصدر من القاعدة ومصدر من الذاكرة.
"""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

from app.brain import book_index

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent.parent
BOOKS_DIR = ROOT / "data" / "classical"

_LOCK = threading.Lock()
_PAGES: list[dict] | None = None
_INDEX: dict[str, list[int]] | None = None
_HEADINGS: dict[str, list[int]] | None = None

_NORMALISED_STOPWORDS = {book_index.normalise(word) for word in book_index.STOPWORDS}

# وزن كلمة في العنوان مقابل كلمة في المتن. العنوان هو اللي بيدل على الباب.
HEADING_WEIGHT = 3.0
BODY_WEIGHT = 1.0


def _load() -> None:
    global _PAGES, _INDEX, _HEADINGS
    pages: list[dict] = []
    index: dict[str, list[int]] = {}
    headings: dict[str, list[int]] = {}
    if BOOKS_DIR.exists():
        for path in sorted(BOOKS_DIR.glob("*.json")):
            try:
                rows = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001 — كتاب تالف مايوقفش الباقي
                logger.warning("classical memory: %s skipped: %s", path.name, exc)
                continue
            for row in rows:
                position = len(pages)
                pages.append({
                    "doc_id": str(row.get("doc_id") or ""),
                    "page": int(row.get("page") or 0),
                    "heading": str(row.get("heading") or ""),
                    "body": str(row.get("body") or ""),
                    "source_name": str(row.get("source_name") or ""),
                    "book": path.stem,
                })
                for word in set(book_index.words_of(row.get("heading") or "")):
                    headings.setdefault(word, []).append(position)
                for word in set(book_index.words_of(row.get("body") or "")):
                    index.setdefault(word, []).append(position)
    _PAGES, _INDEX, _HEADINGS = pages, index, headings
    logger.info("classical memory loaded: %s pages, %s terms", len(pages), len(index))


def loaded() -> bool:
    return _PAGES is not None


def page_count() -> int:
    with _LOCK:
        if _PAGES is None:
            _load()
    return len(_PAGES or [])


def search(question: str, k: int = 3) -> list[dict]:
    """أفضل k صفحة للكتاب، من الذاكرة، بدون أي استعلام على القاعدة."""
    with _LOCK:
        if _PAGES is None:
            _load()
    pages = _PAGES or []
    if not pages:
        return []
    # كلمات الوقف بتتقارن بعد التوحيد: «على» بتتحوّل «علي» في البحث، فكانت
    # بتعدّي كلمة بحث وتطابق كل صفحة فيها «على». (١٩ ديسمبر ٢٠٢٦)
    terms = [word for word in book_index.words_of(question)
             if word not in _NORMALISED_STOPWORDS]
    if not terms:
        return []
    scores: dict[int, float] = {}
    for term in terms:
        for position in (_HEADINGS or {}).get(term, ())[:2000]:
            scores[position] = scores.get(position, 0.0) + HEADING_WEIGHT
        for position in (_INDEX or {}).get(term, ())[:2000]:
            scores[position] = scores.get(position, 0.0) + BODY_WEIGHT
    if not scores:
        return []
    # الترتيب: مجموع الأوزان، وبعده عدد الكلمات المختلفة اللي طابقت.
    ranked = sorted(scores.items(), key=lambda item: -item[1])[: max(k * 4, 8)]
    top = ranked[0][1] or 1.0
    out: list[dict] = []
    for position, score in ranked[:k]:
        page = pages[position]
        out.append({
            "doc_id": page["doc_id"],
            "page": page["page"],
            "heading": page["heading"],
            "body": page["body"],
            "source_name": page["source_name"],
            # مقياس 0..1 زي ts_rank عشان فلتر MIN_RANK يشتغل عليه.
            "rank": round(score / top, 4),
            "internal_test": False,
            "memory": True,
        })
    return out
