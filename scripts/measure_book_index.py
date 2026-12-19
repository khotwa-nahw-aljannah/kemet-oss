"""قياس فهرس الكتب: كام سؤال بقى ليه إشارة موضوع، وإشارته صح ولا لأ.

الأسئلة من بنك التقييم (٢٠٠ سؤال)، وكل سؤال معاه مادته في البنك نفسه، فالقياس
بيجاوب سؤالين: (١) كام سؤال بقى ليه إشارة؟ (٢) الإشارة بتقع على نفس المادة؟
الاسترجاع هنا بكلمات على مقاطعنا — مفيش مزوّد ولا شبكة، فالرقم قابل للتكرار.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.brain import book_index  # noqa: E402

BANK = pathlib.Path("/downloads/kemet-eval-200-noopts-e0559659.jsonl")
CHUNKS = pathlib.Path("data/fiqh-internal-chunks.json")
STOP = {"على", "عن", "في", "من", "ايه", "إيه", "هو", "هي", "ما", "ماذا", "لماذا"}


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[\w\u0621-\u064A]{3,}", book_index.normalise(text))
            if w not in STOP]


def rows(limit: int = 200) -> list[dict]:
    data = [json.loads(line) for line in BANK.read_text(encoding="utf-8").splitlines() if line.strip()]
    return data[:limit]


def retrieve(query: str, chunks: list[dict], limit: int = 2) -> list[dict]:
    query_words = words(query)
    scored = []
    for chunk in chunks:
        text = book_index.normalise(f"{chunk.get('heading', '')} {chunk.get('text', '')}")
        hits = sum(1 for word in query_words if word in text)
        if hits >= 2:
            scored.append((hits, {"doc_id": chunk.get("doc_id"), "page": chunk.get("page"),
                                  "heading": chunk.get("heading")}))
    scored.sort(key=lambda pair: -pair[0])
    return [item for _score, item in scored[:limit]]


def main() -> int:
    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    index = book_index.load()
    data = rows()
    confident = near_only = nothing = 0
    same_subject = 0
    subject_in_candidates = 0
    hit_rows = 0
    complete_before = complete_after = 0
    missing_before = missing_after = 0
    for row in data:
        question = str(row.get("question") or row.get("prompt") or "")
        subject = book_index.family(str(row.get("subject") or ""))
        hits = retrieve(question, chunks)
        if hits:
            hit_rows += 1
            from app.brain import source_register

            plain = source_register.build("الكتاب بيقول في ص ٢٠ كذا.", hits)
            with_index = source_register.build("الكتاب بيقول في ص ٢٠ كذا.", hits, index=index)
            missing_before += len(plain["sources"][0]["missing"])
            missing_after += len(with_index["sources"][0]["missing"])
            complete_before += 0 if plain["sources"][0]["missing"] else 1
            complete_after += 0 if with_index["sources"][0]["missing"] else 1
            continue
        best = book_index.find(index, question, limit=2)
        if best:
            confident += 1
            top = best[0]["score"]
            shown = [t for t in best if t["score"] >= top * 0.99]
            same_subject += 1 if any(book_index.family(t["book"]) == subject for t in shown) else 0
        else:
            near = book_index.candidates(index, question, limit=2)
            if near:
                near_only += 1
                subject_in_candidates += 1 if subject in near else 0
            else:
                nothing += 1
    branches = index["branches"]
    topics = index["topics"]
    report = {
        "questions": len(data),
        "with_retrieval_hit": hit_rows,
        "source_rows_complete_before": complete_before,
        "source_rows_complete_after": complete_after,
        "missing_fields_before": missing_before,
        "missing_fields_after": missing_after,
        "pointer_confident": confident,
        "pointer_confident_same_subject": same_subject,
        "pointer_confident_precision": (round(same_subject / confident, 3) if confident else None),
        "pointer_near_subjects_only": near_only,
        "near_subject_contains_right": subject_in_candidates,
        "pointer_nothing": nothing,
        "index_subjects": len(index["subjects"]),
        "index_branches": len(branches),
        "branches_with_page": sum(1 for b in branches.values() if b.get("page")),
        "branches_no_page_declared": sum(1 for b in branches.values()
                                         if b.get("no_page_reason") == "declared"),
        "branches_no_page_unknown": sum(1 for b in branches.values()
                                        if b.get("no_page_reason") == "unknown"),
        "index_topics": len(topics),
        "topics_usable": sum(1 for t in topics if t.get("usable")),
        "topics_with_page": sum(1 for t in topics if t.get("page")),
        "topics_no_page_declared": sum(1 for t in topics
                                       if t.get("no_page_reason") == "declared"),
        "topics_no_page_unknown": sum(1 for t in topics
                                      if t.get("no_page_reason") == "unknown"),
        "vocabulary": len(index["df"]),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
