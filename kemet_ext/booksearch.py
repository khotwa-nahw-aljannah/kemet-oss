"""بحث جوه كتاب على جهازه: يوصل للصفحة والموضع، مش يقرا الكتاب كله.

الكتاب بيتقسم لصفحات، وكل صفحة بتتفهرس لوحدها، فالناتج بيقول «صفحة كذا»
مش «الكتاب فيه كذا». الاستعلام بيتطبّع من اللهجة الأول، والملف نفسه مش
بيطلع من الجهاز.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from . import dialect
from .memory import normalise

PAGE_BREAK = "\f"


class BookError(ValueError):
    """ملف مش موجود أو مش نص."""


@dataclass
class Page:
    number: int
    text: str

    def snippet(self, query: str, *, width: int = 180) -> str:
        body = self.text
        words = [w for w in normalise(query) if len(w) > 2]
        best, best_pos = "", 0
        for word in words:
            pos = body.find(word)
            if pos >= 0:
                best, best_pos = word, pos
                break
        if not best:
            return body[:width].strip()
        start = max(0, best_pos - width // 3)
        return body[start:start + width].strip()


@dataclass
class Book:
    name: str
    pages: list[Page] = field(default_factory=list)

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def page(self, number: int) -> Page | None:
        for page in self.pages:
            if page.number == number:
                return page
        return None


def split_pages(text: str) -> list[str]:
    if PAGE_BREAK in text:
        parts = text.split(PAGE_BREAK)
    else:
        parts, current, count = [], [], 0
        for line in (text or "").splitlines():
            current.append(line)
            count += 1
            if count >= 30:
                parts.append("\n".join(current))
                current, count = [], 0
        if current:
            parts.append("\n".join(current))
    return [p for p in parts if p.strip()]


def load(path: str, *, name: str = "") -> Book:
    if not os.path.exists(path):
        raise BookError("الملف مش موجود على الجهاز")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
    except (UnicodeDecodeError, OSError) as exc:
        raise BookError("الملف مش نص مقروء") from exc
    pages = [Page(number=i + 1, text=p) for i, p in enumerate(split_pages(text))]
    return Book(name=name or os.path.basename(path), pages=pages)


def from_text(text: str, *, name: str = "كتاب") -> Book:
    return Book(name=name,
                pages=[Page(number=i + 1, text=p) for i, p in enumerate(split_pages(text))])


PREFIXES = ("وال", "بال", "كال", "فال", "ال", "و", "ف", "ب", "ل", "ك")


def _variants(token: str) -> set[str]:
    """«والفاعل» و«الفاعل» و«فاعل» نفس الكلمة في البحث."""
    out = {token}
    for prefix in PREFIXES:
        if token.startswith(prefix) and len(token) - len(prefix) >= 3:
            out.add(token[len(prefix):])
    return out


def _expand(tokens) -> set[str]:
    out: set[str] = set()
    for token in tokens:
        out |= _variants(token)
    return out


def search(book: Book, query: str, *, limit: int = 3) -> list[dict]:
    """بحث داخل الكتاب: صفحة + مقتطف + درجة."""
    terms = [w for w in normalise(dialect.normalize(query)) if len(w) > 2]
    if not terms:
        return []
    scored = []
    for page in book.pages:
        body = _expand(normalise(page.text))
        hits = sum(1 for term in terms if _variants(term) & body)
        if hits:
            scored.append((hits / len(terms), page, hits))
    scored.sort(key=lambda item: (-item[0], item[1].number))
    out = []
    for score, page, hits in scored[:limit]:
        out.append({"page": page.number, "score": round(score, 2), "hits": hits,
                    "snippet": page.snippet(query),
                    "cite": f"{book.name}، ص {page.number}"})
    return out


def locate(book: Book, phrase: str) -> dict:
    """موضع دقيق لعبارة: الصفحة اللي فيها النص حرفيًا."""
    wanted = re.sub(r"\s+", " ", (phrase or "").strip())
    if not wanted:
        return {"found": False, "page": 0, "note": "مفيش عبارة أدور عليها"}
    for page in book.pages:
        if wanted in re.sub(r"\s+", " ", page.text):
            return {"found": True, "page": page.number,
                    "cite": f"{book.name}، ص {page.number}"}
    return {"found": False, "page": 0, "note": "مش لاقي العبارة بنصها"}


def answer(book: Book, query: str) -> str:
    results = search(book, query)
    if not results:
        return "دورت في الكتاب وملقتش حاجة — مش هخمّن."
    top = results[0]
    return f"{top['snippet']}\n\n(المصدر: {top['cite']})"


def limits() -> dict[str, str]:
    return {
        "device": "الكتاب بيتقرا على جهازك، ومش بيطلع لأي خدمة.",
        "pages": "الترقيم بترقيم الملف نفسه (فاصل صفحات أو ٣٠ سطر)، مش ترقيم المطبوع.",
        "honesty": "لو مفيش نتيجة بيقول مش لاقي، مش بيخمّن.",
    }
