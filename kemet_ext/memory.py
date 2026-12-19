"""Documents in, answers with a source out.

Standard library only. No embeddings service, no model call: a BM25-style
keyword index over chunks, with Arabic normalisation so "احمد" and "أحمد" are
the same word. When nothing in the documents matches, it says so instead of
answering from nowhere.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable

_DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
_PUNCT = re.compile(r"[^\w\u0621-\u064A\s]+", re.UNICODE)
# Arabic punctuation lives inside the Arabic block, so it survives the class above.
_ARABIC_PUNCT = re.compile(r"[\u060c\u061b\u061f\u066a-\u066d\u06d4\u066b\u066c]")
_TATWEEL = re.compile(r"\u0640+")
_DIGITS_AR = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# «ال» التعريف بتتشال من البداية بس: الكتاب = كتاب، بس «ال» جوه الكلمة بتفضل.
_DEFINITE = re.compile(r"^ال(?=[\u0621-\u064a]{2,})")


def _latin_fold(text: str) -> str:
    """é→e وü→u: الحرف المميّز بيتطبع لحرفه الأساسي بدل ما يتشال."""
    folded = unicodedata.normalize("NFKD", text)
    return "".join(char for char in folded if not unicodedata.combining(char))


def normalise(text: str) -> list[str]:
    """Lowercase, strip Arabic diacritics, unify letters and digits, drop punctuation."""
    text = _DIACRITICS.sub("", text or "")
    text = _TATWEEL.sub("", text)
    text = text.translate(_DIGITS_AR)      # الأرقام قبل أي تحويل تاني
    text = (text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
                .replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و")
                .replace("ئ", "ي"))
    text = _ARABIC_PUNCT.sub(" ", text)
    text = _latin_fold(text)
    text = _PUNCT.sub(" ", text.lower())
    return [w for w in text.split() if len(w) > 1 or w.isdigit()]


@dataclass
class Chunk:
    id: str
    doc_id: str
    title: str
    text: str
    position: int
    terms: list[str] = field(default_factory=list)

    @property
    def counts(self) -> Counter:
        return Counter(self.terms)


def chunk_text(text: str, *, size: int = 400, overlap: int = 60) -> list[str]:
    """Split on sentence ends, then pack sentences up to ``size`` characters."""
    text = (text or "").strip()
    if not text:
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?؟\n])\s+", text) if s.strip()]
    # جملة أطول من الحجم بتتقسم على حدود كلمات، مش بتفضل مقطع ضخم.
    split_sentences: list[str] = []
    for sentence in sentences:
        while len(sentence) > size:
            cut = sentence.rfind(" ", 0, size)
            cut = cut if cut > 0 else size
            split_sentences.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            split_sentences.append(sentence)
    sentences = split_sentences
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if not current:
            current = sentence
        elif len(current) + 1 + len(sentence) <= size:
            current = f"{current} {sentence}"
        else:
            chunks.append(current)
            tail = ""
            if overlap:
                cut = current[-overlap:]
                space = cut.find(" ")          # مش بنبدأ التداخل في نص كلمة
                tail = cut[space + 1:] if space >= 0 else ""
            current = (tail + " " + sentence).strip() if tail else sentence
    if current:
        chunks.append(current)
    return chunks


@dataclass
class Hit:
    chunk: Chunk
    score: float


def snippet(text: str, limit: int = 300) -> str:
    """مقتطف بينتهي عند جملة أو كلمة، مش في نص كلمة."""
    body = (text or "").strip()
    if len(body) <= limit:
        return body
    window = body[:limit]
    for mark in ("\n", ".", "؟", "!", "،"):
        cut = window.rfind(mark)
        if cut >= limit * 0.6:
            return window[:cut + 1].strip() + " …"
    cut = window.rfind(" ")
    return (window[:cut] if cut > 0 else window).strip() + " …"


class DocumentIndex:
    def __init__(self, *, min_score: float = 0.35) -> None:
        self._chunks: list[Chunk] = []
        self._doc_titles: dict[str, str] = {}
        self.min_score = min_score
        # فهرس مقلوب: كلمة → أرقام المقاطع اللي فيها. البحث مبقاش بيمشي على كل مقطع.
        self._postings: dict[str, set[int]] = {}
        self._counts: list[Counter] = []
        self._avg = 1.0
        self._dirty = True

    def _reindex(self) -> None:
        postings: dict[str, set[int]] = {}
        counts: list[Counter] = []
        for index, chunk in enumerate(self._chunks):
            counter = Counter(chunk.terms)
            counts.append(counter)
            for term in counter:
                postings.setdefault(term, set()).add(index)
        total = sum(len(c.terms) for c in self._chunks)
        self._postings = postings
        self._counts = counts
        self._avg = (total / len(self._chunks)) if self._chunks else 1.0
        self._dirty = False

    # -- building ---------------------------------------------------------
    def add(self, doc_id: str, title: str, text: str) -> int:
        if not doc_id or not (text or "").strip():
            raise ValueError("a document needs an id and text")
        self.remove(doc_id)
        added = 0
        for i, piece in enumerate(chunk_text(text)):
            self._chunks.append(Chunk(id=f"{doc_id}#{i}", doc_id=doc_id, title=title,
                                      text=piece, position=i, terms=normalise(piece)))
            added += 1
        self._doc_titles[doc_id] = title
        self._dirty = True
        return added

    def remove(self, doc_id: str) -> None:
        self._chunks = [c for c in self._chunks if c.doc_id != doc_id]
        self._doc_titles.pop(doc_id, None)
        self._dirty = True

    @property
    def documents(self) -> list[str]:
        return sorted(self._doc_titles)

    @property
    def size(self) -> int:
        return len(self._chunks)

    # -- searching --------------------------------------------------------
    def search(self, query: str, *, k: int = 3) -> list[Hit]:
        terms = normalise(query)
        if not terms or not self._chunks:
            return []
        if self._dirty:
            self._reindex()
        n = len(self._chunks)
        avg = self._avg or 1.0
        # المرشحين بس: أي مقطع فيه واحدة من كلمات الاستعلام
        candidates: set[int] = set()
        for term in set(terms):
            candidates |= self._postings.get(term, set())
        scored: list[Hit] = []
        for index in sorted(candidates):
            chunk = self._chunks[index]
            counts = self._counts[index]
            length = len(chunk.terms) or 1
            score = 0.0
            for term in terms:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                df = len(self._postings.get(term, ())) or 1
                idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
                score += idf * (tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * length / avg))
            if score > 0:
                scored.append(Hit(chunk=chunk, score=round(score, 4)))
        scored.sort(key=lambda h: (-h.score, h.chunk.doc_id, h.chunk.position))
        return scored[:k]

    def threshold(self) -> float:
        """العتبة نسبية: مستند صغير مش معناه «مش لاقي»."""
        if len(self._chunks) <= 2:
            return self.min_score / 3
        return self.min_score

    def answer(self, query: str, *, k: int = 3, snippet_chars: int = 300) -> dict:
        hits = self.search(query, k=k)
        if not hits or hits[0].score < self.threshold():
            return {"found": False, "reply": "مش لاقي ده في مستنداتك.", "hits": []}
        rows = [{"source": f"{h.chunk.title} — مقطع {h.chunk.position + 1}",
                 "doc_id": h.chunk.doc_id, "score": h.score,
                 "text": snippet(h.chunk.text, snippet_chars)} for h in hits]
        return {
            "found": True,
            "reply": f"لقيت {len(rows)} مقطع في مستنداتك — الأول من «{rows[0]['source']}».",
            "hits": rows,
        }
