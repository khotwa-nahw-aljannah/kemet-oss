"""تحميل بنوك أسئلة من بره (JSONL أو JSON) على نفس مخطط مقاطع الدروس.

    python scripts/load_banks.py /downloads/adab.jsonl --subject adab_nusus --bank "الأدب والنصوص"
    python scripts/load_banks.py /path/dir --subject ar --bank "العربي"

كل سؤال بيبقى «الإجابة: …» و«الشرح: …»، والمقطع بيتجمّع ٨٠٠–١١٠٠ حرف،
ورقم الصفحة بيتقرا من الشرح (صN) وإلا ١.
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import re
import sys

TARGET = pathlib.Path(__file__).resolve().parents[1] / "data" / "curriculum-lesson-chunks.json"
MAX_CHARS = 1100


def page_of(text: str) -> int:
    found = re.findall(r"ص\s*([0-9\u0660-\u0669]+)", text or "")
    if not found:
        return 1
    raw = found[-1].translate(str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669",
                                            "0123456789"))
    try:
        return int(raw)
    except ValueError:
        return 1


def items_from(path: pathlib.Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    return data if isinstance(data, list) else [data]


def normalise(item: dict) -> dict | None:
    question = str(item.get("q") or item.get("question") or item.get("text") or "").strip()
    if not question:
        return None
    options = item.get("options") or item.get("choices") or []
    correct = item.get("correct", item.get("answer", item.get("correct_index")))
    answer = ""
    if isinstance(correct, int) and isinstance(options, list) and 0 <= correct < len(options):
        answer = str(options[correct])
    elif isinstance(correct, str) and correct.strip() and not correct.strip().isdigit():
        answer = correct.strip()
    explanation = str(item.get("explanation") or item.get("why") or item.get("comment") or "").strip()
    page = item.get("page") or page_of(explanation)
    return {"q": question, "options": options if isinstance(options, list) else [],
            "answer": answer, "explanation": explanation, "page": int(page or 1)}


def piece(row: dict) -> str:
    lines = []
    if row["options"]:
        lines.append("الاختيارات: " + " · ".join(f"{i+1}) {o}" for i, o in enumerate(row["options"])))
    if row["answer"]:
        lines.append("الإجابة: " + row["answer"])
    if row["explanation"]:
        lines.append("الشرح: " + row["explanation"])
    return "\n".join(lines)


def _chunk(leaf_prefix: str, n: int, subject: str, bank: str, buf: list[str], pages: list[int]) -> dict:
    return {"doc_id": f"curriculum-text:{leaf_prefix}_{n:03d}", "page": pages[0] if pages else 1,
            "heading": f"{subject} — {bank}"[:300], "body": "\n\n".join(buf)[:2400],
            "subject_id": subject, "leaf": f"{leaf_prefix}_{n:03d}"}


def build(paths: list[pathlib.Path], subject: str, bank: str, leaf_prefix: str) -> list[dict]:
    rows, buf, pages, n = [], [], [], 0
    for path in paths:
        for raw in items_from(path):
            row = normalise(raw)
            if not row:
                continue
            body = piece(row)
            if not body:
                continue
            if buf and sum(len(b) for b in buf) + len(body) > MAX_CHARS:
                rows.append(_chunk(leaf_prefix, n, subject, bank, buf, pages))
                n += 1
                buf, pages = [], []
            buf.append(body)
            pages.append(row["page"])
    if buf:
        rows.append(_chunk(leaf_prefix, n, subject, bank, buf, pages))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="ملف JSONL/JSON أو مجلد")
    parser.add_argument("--subject", required=True, help="subject_id زي adab_nusus")
    parser.add_argument("--bank", required=True, help="اسم البنك اللي هيظهر في المصدر")
    parser.add_argument("--leaf", default="", help="بادئة doc_id (الافتراضي = --subject)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    src = pathlib.Path(args.source)
    paths = sorted(pathlib.Path(p) for p in glob.glob(str(src / "*"))) if src.is_dir() else [src]
    paths = [p for p in paths if p.suffix in (".json", ".jsonl")]
    if not paths:
        print("مفيش ملفات JSON/JSONL في " + str(src), file=sys.stderr)
        return 2
    leaf = args.leaf or args.subject
    new_rows = build(paths, args.subject, args.bank, leaf)
    existing = json.loads(TARGET.read_text(encoding="utf-8")) if TARGET.exists() else []
    keep = [r for r in existing if not str(r.get("doc_id", "")).startswith(f"curriculum-text:{leaf}")]
    merged = keep + new_rows
    print(json.dumps({"files": len(paths), "new_chunks": len(new_rows), "total_chunks": len(merged),
                      "chars": sum(len(r["body"]) for r in new_rows)}, ensure_ascii=False))
    if not args.dry_run and new_rows:
        TARGET.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
        print("كتبت " + str(TARGET))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
