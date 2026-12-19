"""يحوّل نص OpenITI (mARkdown) لمقاطع صفحات جاهزة للتحميل.

النص الكلاسيكي بييجي سطر سطر مع علامات `~~` في آخر السطر المكمّل، وعلامة
`PageV07P213` قبل كل صفحة، وسطور `#META#` في الأول. المخرج نفس شكل
`data/fiqh-internal-chunks.json`: [{doc_id, page, heading, body, source_name}].

(١٩ ديسمبر ٢٠٢٦ — نص الفقه اللي عندنا OCR مبعتر، والكلاسيكي نضيف.)
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

PAGE_MARK = re.compile(r"PageV(\d+)P(\d+)")
# عناوين الأبواب في mARkdown: «### |» كتاب، «### ||» باب، «### |||» فصل.
HEADING = re.compile(r"^#{2,4}\s*\|+\s*(.+?)\s*$", re.M)
META = re.compile(r"^#META#.*$", re.M)
TAG = re.compile(r"^#.*$", re.M)


def convert(raw: str, *, book: str, source_name: str) -> list[dict]:
    text = META.sub("", raw)
    # علامة الصفحة في بعض الملفات على سطر لوحده بادئ بـ«# » — بتتشال لو
    # شيلنا كل سطور الـ#، فبنشيل البادئة بس ونسيب العلامة.
    text = re.sub(r"^#\s*(PageV\d+P\d+)", r"\1", text, flags=re.M)
    # سطور الأبواب («### | كتاب الطهارة») بتفضل؛ باقي سطور الـ# بتتشال.
    text = re.sub(r"^(?!#{2,})#.*$", "", text, flags=re.M)

    chapters = [(m.start(), m.group(1).strip()) for m in HEADING.finditer(text)]
    pieces = PAGE_MARK.split(text)
    chunks: list[dict] = []
    cursor = 0
    chapter = ""
    chapter_at = 0
    for index in range(1, len(pieces) - 2, 3):
        page = int(pieces[index + 1])
        body = pieces[index + 2]
        start_at = cursor + len(pieces[index]) + len(pieces[index + 1])
        cursor = start_at + len(body)
        while chapter_at < len(chapters) and chapters[chapter_at][0] <= start_at:
            chapter = chapters[chapter_at][1]
            chapter_at += 1
        # عناوين جوه الصفحة نفسها (فصل/فرع): من غيرها الموضوع الفرعي بيضيع،
        # والبحث على مستوى الباب مابيلاقيهوش. (١٩ ديسمبر ٢٠٢٦.)
        inner = [title for position, title in chapters
                 if start_at < position <= start_at + len(body)]
        heading = " | ".join([part for part in [chapter, *inner[:3]] if part])
        body = body.replace("~~", " ")
        body = re.sub(r"\b(?:ms\d*|QB|QE|milestone)\b", " ", body)
        body = re.sub(r"[A-Za-z]{2,}", " ", body)
        body = re.sub(r"[ \t]+", " ", body)
        body = re.sub(r"\n\s*\n+", "\n", body).strip()
        if len(body) < 120:
            continue
        chunks.append({
            "doc_id": f"book-text:{book}_{page:04d}",
            "page": page,
            "heading": heading or f"{source_name} — صفحة {page}",
            "body": body,
            "source_name": source_name,
        })
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("--book", required=True)
    parser.add_argument("--source-name", required=True)
    args = parser.parse_args()

    raw = Path(args.source).read_text(encoding="utf-8")
    chunks = convert(raw, book=args.book, source_name=args.source_name)
    Path(args.output).write_text(
        json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    total = sum(len(c["body"]) for c in chunks)
    print(f"pages={len(chunks)} chars={total} avg={total // max(1, len(chunks))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
