"""اختبار المثال المضاد (حصاد ChatGPT #2598).

المشكلة: الموديل يعتمد قاعدة عامة («كل أ ب») يكفي مثال واحد صحيح لإبطالها.
الحل: القاعدة والحالات صريحة، والكسر بيتحسب من الحالات نفسها.
"""
from __future__ import annotations

import re

UNIVERSAL = re.compile(r"كل(?:ما)?\s+([^.!؟?\n]+)")
SKIP_PREDICATE = {"في", "من", "على", "عن", "إلى", "الى", "هو", "هي", "اللي", "التي"}
NEGATION = ("ليس", "مش", "غير", "لا يعتبر", "ما يعتبرش")


class CaseError(ValueError):
    """حالة مش مفهومة."""


def _clean(word: str) -> str:
    return re.sub(r"[^\w\u0621-\u064A]", "", str(word or ""))


def rule_from(statement: str) -> tuple[str, str] | None:
    """قاعدة عامة من نص: (الموضوع، المحمول) أو None."""
    match = UNIVERSAL.search(str(statement or ""))
    if not match:
        return None
    words = [_clean(word) for word in match.group(1).split()]
    words = [word for word in words if word]
    if len(words) < 2:
        return None
    subject = words[0]
    predicate = ""
    for word in reversed(words[1:]):
        if word not in SKIP_PREDICATE:
            predicate = word
            break
    return (subject, predicate) if subject and predicate else None


def breaks(rule: tuple[str, str], case: dict) -> bool:
    """حالة بتكسر القاعدة؟ (من نفس أ، ومش من ب)."""
    subject, predicate = rule
    klass = _clean(case.get("class") or "")
    is_member = bool(case.get("is_member"))
    is_predicate = bool(case.get("is_predicate"))
    if not klass:
        raise CaseError("الحالة لازم تقول هي من أنهي صنف")
    if klass != subject or not is_member:
        return False
    return not is_predicate


def check(rule: tuple[str, str], cases: list[dict]) -> dict:
    """هل فيه مثال مضاد بين الحالات؟"""
    counter = []
    for case in cases or []:
        try:
            if breaks(rule, case):
                counter.append(case)
        except CaseError:
            continue
    text = (f"فيه {len(counter)} مثال مضاد للقاعدة «كل {rule[0]} {rule[1]}» — "
            f"القاعدة محتاجة تقييد." if counter else
            f"مفيش مثال مضاد في الحالات المعروضة للقاعدة «كل {rule[0]} {rule[1]}».")
    return {"broken": bool(counter), "counterexamples": counter, "text": text}


def note_for(reply: str) -> str:
    """ملاحظة لو الرد بيقول قاعدة عامة وبيقول في نفس الوقت حالة بتكسرها."""
    rule = rule_from(reply)
    if not rule:
        return ""
    subject, predicate = rule
    body = str(reply or "")
    for sentence in re.split(r"[.!؟?\n]+", body):
        cleaned = _clean(sentence)
        if "كل" in sentence:
            continue  # الجملة دي هي القاعدة نفسها
        if not any(word in sentence for word in NEGATION):
            continue
        if _clean(predicate)[:4] not in cleaned:
            continue
        return (f"القاعدة «كل {subject} {predicate}» ليها استثناء في نفس الرد — "
                f"لازم تتقيّد قبل ما تتعمم.")
    return ""
