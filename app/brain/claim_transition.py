"""مراجع الانتقال بين القضايا (حصاد ChatGPT #2597).

المشكلة: الموديل بينتقل من مقدمة صح لنتيجة **مش لازمة** عنها. الحل هنا محدود
ومعلن: قياس منطقي على الصيغ البسيطة اللي بنعرف نقراها (كل/لا يوجد/بعض + عضوية)،
ولو الصيغة مش مفهومة مابنحكمش — مفيش تخمين.
"""
from __future__ import annotations

import re

ALL = "كل"
NONE = "لا يوجد"
SOME = "بعض"

CLAIM = re.compile(r"(كل|لا يوجد|بعض)\s+(\S+)\s+(?:هي\s+|هو\s+)?(\S+)")
MEMBERSHIP = re.compile(r"(\S+)\s+(?:من|ضمن|يعتبر من)\s+(\S+)")


class LogicError(ValueError):
    """الصيغة مش في النطاق المدعوم."""


def _clean(word: str) -> str:
    return re.sub(r"[^\w\u0621-\u064A]", "", str(word or ""))


def parse(statement: str) -> tuple[str, str, str]:
    """(نوع القضية، الموضوع، المحمول) أو LogicError."""
    body = str(statement or "").strip()
    match = CLAIM.search(body)
    if match:
        kind, subject, predicate = match.group(1), _clean(match.group(2)), _clean(match.group(3))
        if subject and predicate:
            return kind, subject, predicate
    match = MEMBERSHIP.search(body)
    if match:
        return "عضو", _clean(match.group(1)), _clean(match.group(2))
    raise LogicError(f"الصيغة مش في النطاق المدعوم: {body[:60]}")


def follows(premises: list[str], conclusion: str) -> dict:
    """هل النتيجة بتلزم من المقدمات؟ (نطاق محدود ومعلن)"""
    parsed = []
    for statement in premises or []:
        try:
            parsed.append(parse(statement))
        except LogicError:
            return {"decided": False, "follows": None,
                    "text": "مقدمة مش في النطاق المدعوم — مفيش حكم."}
    try:
        kind, subject, predicate = parse(conclusion)
    except LogicError:
        return {"decided": False, "follows": None, "text": "النتيجة مش في النطاق المدعوم."}

    universal = {(sub, pred) for (k, sub, pred) in parsed if k == ALL}
    negated = {(sub, pred) for (k, sub, pred) in parsed if k == NONE}
    partial = {(sub, pred) for (k, sub, pred) in parsed if k == SOME}

    if kind == "عضو":
        # «ج من أ» + «كل أ ب» ⇒ «ج من ب» — ولازم المقدمتين مع بعض.
        member, klass = subject, predicate
        memberships = {(sub, pred) for (k, sub, pred) in parsed if k == "عضو"}
        if (member, klass) in memberships:
            return {"decided": True, "follows": True, "text": "العضوية مقدمة صريحة."}
        for (sub, pred) in universal:
            if pred == klass and (member, sub) in memberships:
                return {"decided": True, "follows": True,
                        "text": (f"لأن كل {sub} {pred}، و{member} من {sub} — "
                                 f"الانتقال سليم.")}
        return {"decided": True, "follows": False,
                "text": f"مفيش مقدمة تقول إن {member} من {klass} — الانتقال مش لازم عنها."}
    if kind == ALL:
        if (subject, predicate) in universal:
            return {"decided": True, "follows": True, "text": "القضية نفسها مقدمة."}
        return {"decided": True, "follows": False,
                "text": f"مفيش مقدمة تقول «كل {subject} {predicate}» — التعميم مش لازم عنها."}
    if kind == NONE:
        if (subject, predicate) in negated or (predicate, subject) in negated:
            return {"decided": True, "follows": True, "text": "النفي مقدمة صريحة."}
        return {"decided": True, "follows": False,
                "text": f"مفيش مقدمة تنفي «{subject} {predicate}»."}
    if kind == SOME:
        if (subject, predicate) in partial or (subject, predicate) in universal:
            return {"decided": True, "follows": True, "text": "الجزئية مقدمة أو لازمة من الكلية."}
        return {"decided": True, "follows": False,
                "text": f"مفيش مقدمة تقول «بعض {subject} {predicate}»."}
    raise LogicError("نوع قضية غير مدعوم")
