#!/usr/bin/env python3
"""OCR بديل بمحرك رؤية (Gemini) — جاهز، ومش بيشتغل من غير مفتاح.

الاستخدام:
    GEMINI_API_KEY=... python3 scripts/gemini_ocr.py --pages 15-191 --out /tmp/gemini-ocr
    GEMINI_API_KEY=... python3 scripts/gemini_ocr.py --pages 15-191 --out /tmp/gemini-ocr --score

بيشتغل على دفعات مع إعادة محاولة عند 429/5xx، وبيحفظ نص كل صفحة في <out>/pNNN.txt
وملف <out>/state.json فيه الموديل والزمن وعدد المحاولات لكل صفحة.
--score بيقيس على نفس الـ٣٠ صفحة المرجعية بسكربت ocr-score.py.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.request

PDF = ("/downloads/كتاب المرشد فقه شافعي Shared by مذكرات الصف الثاني "
       "الثانوي الازهري-1.pdf")
MODEL = os.environ.get("KEMET_VISION_MODEL", "gemini-2.0-flash")
ENDPOINT = ("https://generativelanguage.googleapis.com/v1beta/models/"
            "{model}:generateContent?key={key}")
PROMPT = ("استخرج كل النص العربي المطبوع في الصورة حرفيًا كما هو، سطر بسطر، "
          "بدون شرح وبدون ترجمة. لو فيه جدول اكتب صفوفه كما تظهر. لو جزء مش واضح "
          "اكتب [غير واضح] مكانه وماتخمّنش.")
SAMPLE = "/downloads/fiqh-ocr-sample-6a0ace9a.jsonl"
SCORER = "/downloads/ocr-score-c4011b65.py"


def render(page: int, outdir: str, dpi: int = 400) -> str:
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, "p%03d.png" % page)
    if os.path.exists(png):
        return png
    base = os.path.join(outdir, "p%03d" % page)
    subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-f", str(page),
                    "-l", str(page), "-png", PDF, base], check=True)
    for name in os.listdir(outdir):
        if name.startswith("p%03d" % page) and name.endswith(".png"):
            os.replace(os.path.join(outdir, name), png)
            break
    return png


def call_gemini(png: str, key: str, model: str, tries: int = 4) -> tuple[str, dict]:
    data = base64.b64encode(open(png, "rb").read()).decode()
    body = json.dumps({
        "contents": [{"parts": [
            {"text": PROMPT},
            {"inline_data": {"mime_type": "image/png", "data": data}},
        ]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 8192},
    }).encode()
    url = ENDPOINT.format(model=model, key=key)
    last = ""
    for attempt in range(1, tries + 1):
        req = urllib.request.Request(url, data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as response:
                payload = json.loads(response.read().decode())
            text = "".join(
                part.get("text", "")
                for cand in payload.get("candidates", [])
                for part in cand.get("content", {}).get("parts", [])
            )
            return text.strip(), {"attempts": attempt, "model": model}
        except urllib.error.HTTPError as error:
            last = "HTTP %s" % error.code
            if error.code in (429, 500, 502, 503, 504) and attempt < tries:
                time.sleep((2 ** attempt) + random.random())
                continue
            raise RuntimeError("Gemini رفض: %s — %s" % (last, error.read()[:300])) from None
        except (urllib.error.URLError, TimeoutError) as error:
            last = str(error)
            if attempt < tries:
                time.sleep((2 ** attempt) + random.random())
                continue
            raise RuntimeError("شبكة: %s" % last) from None
    raise RuntimeError("فشل بعد %d محاولة: %s" % (tries, last))


def parse_pages(spec: str) -> list[int]:
    pages: list[int] = []
    for piece in spec.split(","):
        piece = piece.strip()
        if "-" in piece:
            start, end = piece.split("-", 1)
            pages.extend(range(int(start), int(end) + 1))
        elif piece:
            pages.append(int(piece))
    return pages


def score(outdir: str) -> None:
    """يقيس على نفس الـ٣٠ صفحة المرجعية، والمحاذاة على النص القديم مش على المرجع."""
    import difflib
    import re

    if not (os.path.exists(SAMPLE) and os.path.exists(SCORER)):
        print("ملفات المرجع/المسطرة مش موجودة — القياس متخطّى")
        return

    def norm(text: str) -> str:
        text = re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", text)
        text = re.sub(r"[^\u0621-\u064a0-9\u0660-\u0669A-Za-z]", "", text)
        for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي"),
                     ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
            text = text.replace(a, b)
        return text

    rows = [json.loads(line) for line in open(SAMPLE, encoding="utf-8") if line.strip()]
    out_rows = []
    for row in rows:
        path = os.path.join(outdir, "p%03d.txt" % row["page"])
        if not os.path.exists(path):
            out_rows.append(row)
            continue
        words = open(path, encoding="utf-8", errors="ignore").read().split()
        anchor = [norm(w) for w in row["chunk_text"].split()]
        width = len(anchor) or 1
        best, offset = -1, 0
        for start in range(0, max(1, len(words) - width + 1)):
            cand = [norm(w) for w in words[start:start + width]]
            sm = difflib.SequenceMatcher(None, cand, anchor, autojunk=False)
            hit = sum(block.size for block in sm.get_matching_blocks())
            if hit > best:
                best, offset = hit, start
        out_rows.append({**row, "chunk_text": " ".join(words[offset:offset + width])})
    tmp = os.path.join(outdir, "scored.jsonl")
    with open(tmp, "w", encoding="utf-8") as handle:
        for row in out_rows:
            handle.write(json.dumps({k: row[k] for k in (
                "page", "chunk_text", "reference_text", "correct_words",
                "total_words", "strict_correct_words")}, ensure_ascii=False) + "\n")
    subprocess.run([sys.executable, SCORER, tmp], check=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", default="15-191")
    parser.add_argument("--out", default="/tmp/gemini-ocr")
    parser.add_argument("--dpi", type=int, default=400)
    parser.add_argument("--score", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("GEMINI_API_KEY مش موجود — السكربت جاهز ومش هيشتغل من غير مفتاح.")
        return 2

    os.makedirs(args.out, exist_ok=True)
    state_path = os.path.join(args.out, "state.json")
    state = json.load(open(state_path)) if os.path.exists(state_path) else {}
    pages = parse_pages(args.pages)
    if args.limit:
        pages = pages[: args.limit]
    for page in pages:
        if str(page) in state:
            continue
        started = time.time()
        png = render(page, os.path.join(args.out, "img"), args.dpi)
        try:
            text, meta = call_gemini(png, key, MODEL)
        except RuntimeError as error:
            state[str(page)] = {"ok": False, "error": str(error)}
            json.dump(state, open(state_path, "w"), ensure_ascii=False)
            print("p%03d فشل: %s" % (page, error), flush=True)
            continue
        open(os.path.join(args.out, "p%03d.txt" % page), "w",
             encoding="utf-8").write(text)
        state[str(page)] = {"ok": True, "chars": len(text), "model": meta["model"],
                            "attempts": meta["attempts"],
                            "ms": int((time.time() - started) * 1000)}
        json.dump(state, open(state_path, "w"), ensure_ascii=False)
        print("p%03d %d حرف · %.1f ث" % (page, len(text), time.time() - started),
              flush=True)

    done = sum(1 for v in state.values() if v.get("ok"))
    print("خلص %d صفحة من %d" % (done, len(state)))
    if args.score:
        score(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
