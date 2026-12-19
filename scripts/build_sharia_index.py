"""تحويل بنك الأسئلة الشرعية (fiqh-sharia-slices.jsonl) لمقاطع في الفهرس.

الأمانة أولًا: الصف في البنك **مش** نص الكتاب. اللي فيه: نص السؤال، والإجابة
الصحيحة، وسلسلة تخريج (اسم الكتاب + الصفحة + أرقام الحديث). فبنفهرسه بوسم
صريح «بنك أسئلة مُخرَّج» — الاستشهاد بيقول مصدره الحقيقي، ومابيدّعيش إنه متن.

الاستخدام:
    python scripts/build_sharia_index.py /downloads/fiqh-sharia-slices-0c1fc2e2.jsonl
"""

from __future__ import annotations

import json
import pathlib
import sys

OUT = pathlib.Path("data/sharia-bank-chunks.json")
BANK_LABEL = "بنك أسئلة مُخرَّج"


def _clean(value) -> str:
    text = str(value if value is not None else "").strip()
    return "" if text.lower() in ("none", "null") else text


def build(source: pathlib.Path) -> list[dict]:
    chunks: list[dict] = []
    for position, raw in enumerate(source.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        question = _clean(row.get("q"))
        answer = _clean(row.get("correct_answer"))
        explanation = _clean(row.get("explanation"))
        page = _clean(row.get("page"))
        if not question or not page.isdigit():
            continue
        book = _clean(row.get("book"))
        bank_name = _clean(row.get("bank_name")) or _clean(row.get("bank"))
        source_name = (f"{book}" if book else f"{BANK_LABEL} — {bank_name}").strip()
        body = "\n".join(part for part in (
            f"سؤال: {question}",
            f"الإجابة: {answer}" if answer else "",
            explanation,
        ) if part)
        chunks.append({
            "doc_id": f"sharia-bank-{position:05d}",
            "page": int(page),
            "heading": _clean(row.get("topic")) or bank_name or f"صفحة {page}",
            "body": body,
            "source_name": source_name,
            "subject": _clean(row.get("subject")),
        })
    return chunks


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: build_sharia_index.py <jsonl>")
        return 2
    chunks = build(pathlib.Path(argv[1]))
    OUT.write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"CHUNKS {len(chunks)} -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
