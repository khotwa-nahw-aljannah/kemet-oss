"""فحوص نصية حتمية: إنجليزي · تشكيل · تصحيح أعمى.

البنود: #C-53 مدقق اللغة الإنجليزية · #C-767 فاصل أخطاء التشكيل الشكلية
والمعنوية · #C-455 محاكاة التصحيح الأعمى.
"""
from __future__ import annotations

import re

from app.brain import book_index

# ---------- #C-53 إنجليزي ----------
IRREGULAR = {"recieve": "receive", "seperate": "separate", "definately": "definitely",
             "occured": "occurred", "beleive": "believe", "wich": "which",
             "thier": "their", "alot": "a lot", "becuase": "because",
             "enviroment": "environment", "goverment": "government"}
WORD = re.compile(r"[A-Za-z']+")
VOWEL = re.compile(r"^[aeiouAEIOU]")


def english_issues(text: str) -> list[dict]:
    """أخطاء إنجليزي معلنة: إملاء شائع · a/an · حرف كبير أول الجملة."""
    body = str(text or "")
    issues = []
    for word in WORD.findall(body):
        lower = word.lower()
        if lower in IRREGULAR:
            issues.append({"kind": "spelling", "found": word, "fix": IRREGULAR[lower]})
    for match in re.finditer(r"\b(a|an)\s+([A-Za-z]+)", body):
        article, word = match.group(1), match.group(2)
        needs_an = bool(VOWEL.match(word))
        if (article == "a" and needs_an) or (article == "an" and not needs_an):
            issues.append({"kind": "article", "found": match.group(0),
                           "fix": f"{'an' if needs_an else 'a'} {word}"})
    for sentence in re.split(r"(?<=[.!?])\s+", body.strip()):
        first = WORD.search(sentence)
        if first and first.group(0)[0].islower() and len(sentence) > 3:
            issues.append({"kind": "capital", "found": first.group(0),
                           "fix": first.group(0).capitalize()})
    return issues


# ---------- #C-767 تشكيل ----------
TASHKEEL = re.compile(r"[\u064B-\u0652\u0670]")


def strip_tashkeel(text: str) -> str:
    return TASHKEEL.sub("", str(text or ""))


def tashkeel_split(student: str, correct: str) -> dict:
    """يفصل خطأ التشكيل الشكلي عن اللي بيغيّر المعنى."""
    body = str(student or "")
    correct_body = str(correct or "")
    # الحروف مختلفة → معنوي، سواء فيه تشكيل ولا لأ.
    if strip_tashkeel(body) != strip_tashkeel(correct_body):
        return {"kind": "معنوي", "note": "الحروف نفسها مختلفة — ده مش تشكيل، ده متن تاني."}
    if not TASHKEEL.search(body) and not TASHKEEL.search(correct_body):
        return {"kind": "بلا تشكيل", "note": ""}
    if body != correct_body:
        return {"kind": "شكلي", "note": "التشكيل مختلف بس الحروف زي ما هي — "
                                        "مش خطأ في المتن."}
    return {"kind": "مطابق", "note": ""}


# ---------- #C-455 تصحيح أعمى ----------
BANDS = (("كامل", 0.8), ("ناقص", 0.5), ("ضعيف", 0.0))


def blind_grade(*, answer: str, required_points: list[str]) -> dict:
    """تقدير الإجابة من غير ما نشوف الإجابة النموذجية — بالنقاط المطلوبة بس."""
    words = set(book_index.words_of(answer))
    covered = [point for point in required_points or []
               if set(book_index.words_of(point)) & words]
    share = len(covered) / len(required_points) if required_points else 0.0
    band = next(name for name, floor in BANDS if share >= floor)
    return {"band": band, "share": round(share, 2), "covered": covered,
            "missing": [point for point in required_points or [] if point not in covered]}
