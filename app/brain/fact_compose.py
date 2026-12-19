"""إجابة واقعة بالتركيب ثم التحقق: الموديل يكتب جملة من مقطع، والفحص ميكانيكي."""
from __future__ import annotations

import re

from app.brain import answer_gate

NUMBERS = re.compile(r"[0-9\u0660-\u0669]+(?:[.,][0-9\u0660-\u0669]+)?")

STOP = {"الذي", "التي", "هذا", "هذه", "ذلك", "تلك", "كان", "كانت", "يكون",
        "على", "إلى", "الى", "عن", "هو", "هي", "في", "من", "أن", "ان",
        "مع", "بعد", "قبل", "بين", "حيث", "كما", "لكن", "أو", "او", "ثم",
        "كل", "بعض", "غير", "حتى", "عند", "لأن", "لان", "وهو", "وهي",
        "قد", "ما", "لا", "بل", "هل", "إن", "اذا", "إذا", "وقد", "وكان",
        "وهذا", "وهذه", "منه", "منها", "فيه", "فيها", "عليه", "عليها",
        "له", "لها", "به", "بها", "أي", "اي", "أما", "اما", "إذ", "اذ"}

REFUSAL_MARKS = ("لا", "لا يوجد", "مفيش", "لا توجد", "غير موجود")


def _normalise_digits(text: str) -> str:
    return str(text or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


def _first_sentence(text: str) -> str:
    body = str(text or "").strip()
    if not body:
        return ""
    body = body.split("\n")[0].strip()
    parts = re.split(r"(?<=[.؟!])\s+", body)
    return parts[0].strip() if parts else body


def _content_words(sentence: str) -> list[str]:
    words = re.split(r"\W+", _normalise_digits(sentence))
    return [word for word in words
            if len(word) >= 3 and word not in STOP and not word.isdigit()]


def contained(sentence: str, chunk: str):
    body = _normalise_digits(chunk)
    flat = answer_gate._norm(body)
    for number in NUMBERS.findall(_normalise_digits(sentence)):
        if number not in body and number.replace(",", "") not in body.replace(",", ""):
            return False, "رقم مش في المقطع: " + number
    for word in _content_words(sentence):
        if not answer_gate._has_word(flat, word):
            return False, "كلمة مش في المقطع: " + word
    return True, ""


def prompt_for(question: str, chunk: str) -> str:
    return (
        "جاوب السؤال ده في جملة واحدة قصيرة، من النص اللي تحت بس.\n"
        "ممنوع تضيف أي رقم أو اسم مش مكتوب فيه.\n"
        "لو النص مش بيقول الجواب صريح، اكتب كلمة واحدة: لا\n\n"
        f"السؤال: {question}\n\nالمقطع:\n{chunk[:2000]}"
    )


def relation_present(sentence: str, question: str) -> bool:
    """عبارة العلاقة نفسها في جملة المصدر؟ «أكبر كوكب» مش «أكبر» لوحدها.

    «زحل أكبر من الأرض» فيها أكبر وفيها كوكب، ومش بتقول إنه أكبر كوكب.
    (١٧ ديسمبر ٢٠٢٦ — قرار الوالد: العبارة، مش الكلمتين.)
    """
    flat = answer_gate._norm(sentence)
    q = answer_gate._norm(question)
    match = re.search(r"(اكبر|اصغر|اطول|اقدم|اسرع)\s+(\S+)", q)
    if not match:
        return True
    sup, head = match.group(1), match.group(2)
    stem = head[:3] if len(head) >= 3 else head
    # الجمع المكسور بيغيّر الجذر («كوكب» ← «الكواكب»)، فبنقبل أول حرفين
    # بعد «أكبر» مباشرةً — القرب من «أكبر» هو اللي بيمنع المطابقة العشوائية.
    stem2 = head[:2]
    patterns = (
        sup + r"\s+\S*" + re.escape(stem),
        sup + r"\s+(?:ال)?\S*" + re.escape(stem2),
        re.escape(stem) + r"\S*\s+\S*\s*ال" + sup,
        sup + r"(?:ه|ها)\b",
        r"ال" + sup + r"\s+\S*" + re.escape(stem),
    )
    if any(re.search(pattern, flat) for pattern in patterns):
        return True
    definite = "ال" + sup
    if definite in flat:
        words = flat.split()
        for index, word in enumerate(words):
            if definite in word:
                window = " ".join(words[max(0, index - 6):index + 7])
                if stem2 in window:
                    return True
        scope = _scope_phrase(q)
        if scope and scope in flat:
            return True
    return False


def _scope_phrase(question: str) -> str:
    match = re.search(r"(?:في|فى|على|بين)\s+((?:ال)?\S+(?:\s+(?:ال)?\S+){0,3})",
                      answer_gate._norm(question))
    return match.group(1).strip(" ؟?،,.!") if match else ""


def candidate_sentences(chunk: str, question: str) -> list[str]:
    """الجمل اللي بتحمل موضوع السؤال (الاسم بعد «أكبر») — دي بس اللي تتحاكم."""
    head = re.search(r"(?:اكبر|اصغر|اطول|اقدم|اسرع)\s+(\S+)",
                     answer_gate._norm(question))
    heads = [head.group(1)] if head else []
    sentences = [part.strip() for part in re.split(r"(?<=[.؟!])\s+", str(chunk or ""))
                 if len(part.strip()) >= 30]
    if not heads:
        return sentences
    # الصفحة ممكن تقول «أكبر الكواكب» أو «أكبرها» مش «أكبر كوكب»: بنطابق
    # جذر الكلمة (٣ حروف) في المصدر، والتحقق على الجواب يفضل صارم.
    stems = [word[:3] for word in heads if len(word) >= 3]
    carrying = []
    for part in sentences:
        flat = answer_gate._norm(part)
        if not any(mark in flat for mark in ("اكبر", "اصغر", "اطول", "اقدم")):
            continue
        if any(stem in flat for stem in stems) or any(
                answer_gate._has_word(part, word) for word in heads):
            carrying.append(part)
    return carrying or sentences


async def compose(question: str, hits: list, call_model, max_hits: int = 3):
    """(الجملة، المقطع) أو ("", None). بيجرّب المقاطع بالترتيب."""
    for hit in (hits or [])[:max_hits]:
        chunk = str(hit.get("body") or "")
        if len(chunk) < 80:
            continue
        sentence_source = ""
        for candidate in candidate_sentences(chunk, question)[:2]:
            if relation_present(candidate, question):
                sentence_source = candidate
                break
        if not sentence_source:
            continue
        try:
            raw = await call_model(prompt_for(question, sentence_source))
        except Exception:  # noqa: BLE001
            continue
        sentence = _first_sentence(raw)
        if not sentence or sentence.strip() in REFUSAL_MARKS:
            continue
        ok, _why = contained(sentence, sentence_source)
        if not ok:
            continue
        ok_gate, _gate_why = answer_gate.gate(question, sentence)
        if not ok_gate:
            continue
        return sentence, hit
    return "", None
