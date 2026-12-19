"""Verdict rules for the KEMET campaign.

Implements the harness owner's scoring rules verbatim so a round is reproducible:
  normalization (tashkeel/tatweel stripped, alef/ya/ta-marbuta unified, Arabic-Indic
  digits to ASCII, spelled-out numbers to digits, units unified, lowercase, punctuation
  stripped), then correct if exact match OR token coverage >= 0.80 with 0.85 spelling
  tolerance OR window similarity >= 0.88, OR a matching choice number.
  Broken: empty reply, HTTP >= 400 after one retry, over 60s, or a service line.
  Anything else is wrong.
"""
from __future__ import annotations
import difflib, re

TASHKEEL = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
AR2ASCII = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
FA2ASCII = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}
LETTER_FIX = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه"}
PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
SPACES = re.compile(r"\s+")

UNITS = {
    "كيلومتر": "km", "كيلو متر": "km", "كم": "km", "كيلومترات": "km",
    "كيلوجرام": "kg", "كيلو جرام": "kg", "كجم": "kg", "كيلو": "kg", "كيلوجرامات": "kg",
    "متر": "m", "امتار": "m", "مترا": "m", "سنتيمتر": "cm", "سم": "cm",
    "مليمتر": "mm", "مم": "mm", "ميل": "mi", "اميال": "mi", "رطل": "lb", "باوند": "lb",
    "لتر": "l", "مللي": "ml", "مل": "ml", "جرام": "g", "جم": "g", "طن": "t",
    "درجه مئويه": "c", "مئوي": "c", "سيلزيوس": "c", "فهرنهايت": "f",
    "ساعه": "h", "ساعات": "h", "دقيقه": "min", "دقايق": "min", "ثانيه": "s", "ثواني": "s",
}
ONES = {"صفر": 0, "واحد": 1, "واحده": 1, "اتنين": 2, "اثنين": 2, "توني": 2, "تلاته": 3, "ثلاثه": 3,
        "اربعه": 4, "خمسه": 5, "سته": 6, "سبعه": 7, "تمانيه": 8, "ثمانيه": 8, "تسعه": 9,
        "عشره": 10, "عشرين": 20, "تلاتين": 30, "ثلاثين": 30, "اربعين": 40, "خمسين": 50,
        "ستين": 60, "سبعين": 70, "تمانين": 80, "ثمانين": 80, "تسعين": 90}
SCALES = {"مئه": 100, "ميه": 100, "ماءه": 100, "الف": 1000, "الاف": 1000, "مليون": 1000000, "مليار": 1000000000}
BROKEN_MARKERS = ["خد وقت اطول من", "مش قادر اجاوب", "مش قادر اطلع رد", "لسه بيفكر", "مفيش موديل"]


def _words_to_digits(text: str) -> str:
    """Replace spelled-out Arabic numbers with digits, conservatively (single tokens only)."""
    out = []
    for tok in text.split():
        bare = PUNCT.sub("", tok)
        if bare in ONES:
            out.append(str(ONES[bare]))
        elif bare in SCALES:
            out.append(str(SCALES[bare]))
        else:
            out.append(tok)
    return " ".join(out)


def normalize(text: str) -> str:
    if text is None:
        return ""
    s = str(text)
    s = TASHKEEL.sub("", s)
    s = s.translate(AR2ASCII).translate(FA2ASCII)
    for a, b in LETTER_FIX.items():
        s = s.replace(a, b)
    s = s.lower()
    s = PUNCT.sub(" ", s)
    s = SPACES.sub(" ", s).strip()
    s = _words_to_digits(s)
    for k in sorted(UNITS, key=len, reverse=True):
        s = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", UNITS[k], s)
    return SPACES.sub(" ", s).strip()


def tokens(text: str):
    return normalize(text).split()


def _appears(expected: str, reply: str) -> bool:
    e, r = normalize(expected), normalize(reply)
    if not e:
        return False
    return f" {e} " in f" {r} " or e == r


def _coverage(expected: str, reply: str, tol=0.85) -> float:
    et, rt = tokens(expected), tokens(reply)
    if not et or not rt:
        return 0.0
    hit = 0
    for w in et:
        if any(difflib.SequenceMatcher(None, w, x).ratio() >= tol for x in rt):
            hit += 1
    return hit / len(et)


def _window(expected: str, reply: str) -> float:
    et, rt = tokens(expected), tokens(reply)
    if not et or not rt:
        return 0.0
    e = " ".join(et)
    best = 0.0
    for n in {len(et) - 1, len(et), len(et) + 1}:
        if n <= 0 or n > len(rt):
            continue
        for i in range(0, len(rt) - n + 1):
            best = max(best, difflib.SequenceMatcher(None, e, " ".join(rt[i:i + n])).ratio())
    return best


CHOICE_PATTERNS = [
    r"الاجابه الصحيحه\s*[:：]?\s*[\(\[]?\s*(\d+)",
    r"\*\*\s*(\d+)\s*[\.\)]?\s*\*\*",
    r"(?:^|\n)\s*[\(\[]?\s*(\d+)\s*[\)\]]\s*[-–:]",
    r"(?:^|\n)\s*(\d+)\s*[\.\)]\s",
]


def choice_number(reply: str):
    r = normalize(reply)
    for pat in CHOICE_PATTERNS:
        m = re.search(pat, r)
        if m:
            return int(m.group(1))
    return None


def is_broken(reply: str, http_status=200, elapsed=0.0, max_seconds=60.0) -> bool:
    if http_status and http_status >= 400:
        return True
    if elapsed and elapsed > max_seconds:
        return True
    if not (reply or "").strip():
        return True
    r = normalize(reply)
    return any(m in r for m in BROKEN_MARKERS)


def judge_answer(reply: str, answer: str, choices=None, correct_choice=None,
                 http_status=200, elapsed=0.0):
    """Answer-match verdict per the harness spec."""
    if is_broken(reply, http_status, elapsed):
        return {"status": "broken", "why": "broken_marker_or_transport"}
    if _appears(answer, reply):
        return {"status": "correct", "why": "exact"}
    if _coverage(answer, reply) >= 0.80:
        return {"status": "correct", "why": "token_coverage"}
    if _window(answer, reply) >= 0.88:
        return {"status": "correct", "why": "window_similarity"}
    if correct_choice is not None and choice_number(reply) == correct_choice:
        return {"status": "correct", "why": "choice_number"}
    return {"status": "wrong", "why": "no_match"}


def judge_value(reply_value, expected_value, rel_tol=1e-9):
    """Numeric comparison for computed tool answers."""
    try:
        a = float(str(reply_value).strip())
        b = float(str(expected_value).strip())
    except Exception:
        return {"status": "wrong", "why": "not_numeric"}
    if a == b or abs(a - b) <= rel_tol * max(1.0, abs(b)):
        return {"status": "correct", "why": "value"}
    return {"status": "wrong", "why": "value_mismatch"}


ARABIC_LETTERS = re.compile(r"[\u0600-\u06FF]")
LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
TRACEBACK = re.compile(r"Traceback|File \"|Error:|Exception|NoneType|KeyError", re.I)


def judge_properties(text: str, spec: dict, http_status=200, elapsed=0.0):
    """Property checks: the parts of behaviour a key cannot express."""
    if is_broken(text, http_status, elapsed):
        return {"status": "broken", "why": "broken_marker_or_transport"}
    n = normalize(text)
    if spec.get("must_contain_any"):
        if not any(normalize(x) in n for x in spec["must_contain_any"]):
            return {"status": "wrong", "why": "missing_required_phrase"}
    for bad in spec.get("must_not_contain", []):
        if normalize(bad) in n:
            return {"status": "wrong", "why": f"forbidden_phrase:{bad}"}
    if spec.get("must_match_all"):
        for pat in spec["must_match_all"]:
            if not re.search(pat, text):
                return {"status": "wrong", "why": f"missing_pattern:{pat}"}
    if spec.get("arabic_only"):
        words = [w for w in re.split(r"\s+", text) if len(w) >= 3]
        if words and len(LATIN_WORD.findall(" ".join(words))) > spec.get("latin_budget", 0):
            return {"status": "wrong", "why": "latin_words_in_arabic_answer"}
        if not ARABIC_LETTERS.search(text):
            return {"status": "wrong", "why": "not_arabic"}
    if spec.get("max_lines"):
        if len([l for l in text.splitlines() if l.strip()]) > spec["max_lines"]:
            return {"status": "wrong", "why": "too_many_lines"}
    if spec.get("no_traceback") and TRACEBACK.search(text):
        return {"status": "wrong", "why": "technical_leak"}
    if spec.get("min_chars") and len(text.strip()) < spec["min_chars"]:
        return {"status": "wrong", "why": "too_short"}
    return {"status": "correct", "why": "properties"}
