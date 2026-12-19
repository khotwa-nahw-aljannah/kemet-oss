"""فحوصات الرد قبل ما الطالب يشوفه: معادلة · إعراب · رسم.

كل فحص حتمي وبيرجّع ملاحظة واحدة قصيرة بس لما يلاقي غلط فعلي. لو الرد سليم
مفيش أي ملاحظة — يعني السلوك القديم زي ما هو.
"""
from __future__ import annotations

import re

from app.brain import (answer_consistency, chem_balance, claim_transition, counterexample,
                       edge_cases, graph_read, irab_position, reasoning_loop,
                       solution_domain)

# لو الرد بيشرح غلطة شائعة، مفيش ملاحظة — الشكل نفسه مش ادعاء من الموديل.
HEDGES = ("غلط", "الصح", "تصحيح", "شائع", "خطأ", "مش صح")
TRANSITION = re.compile(
    r"(?:بما أن|لأن|من المعطى)\s+(.{3,120}?)[،.]?\s*(?:إذن|فإن|ينتج أن|يبقى)\s+(.{3,120}?)(?:\.|$|\n)")

CASE_WORDS = {"مرفوع": "رفع", "منصوب": "نصب", "مجرور": "جر", "مجزوم": "جزم"}
PAIR = re.compile(r"\(\s*(-?\d+(?:\.\d+)?)\s*[,،]\s*(-?\d+(?:\.\d+)?)\s*\)")
_roles = "|".join(sorted((re.escape(name) for name in irab_position.ROLES),
                         key=len, reverse=True))
_markers = "|".join(sorted((re.escape(name) for name in
                            {"الضمة", "الفتحة", "الكسرة", "السكون", "الواو",
                             "الألف", "الياء", "ثبوت النون", "حذف النون"}),
                           key=len, reverse=True))
IRAB_CLAIM = re.compile(rf"({_roles})\s+(مرفوع|منصوب|مجرور|مجزوم)"
                        rf"(?:\s+ب(?:ال)?({_markers}))?")


def chem_notes(reply: str) -> list[str]:
    """ملاحظات المعادلات الغلط في الرد."""
    return [note["text"] for note in chem_balance.notes_for(reply)]


def irab_notes(reply: str) -> list[str]:
    """ملاحظات ادعاءات الإعراب المتناقضة في الرد."""
    notes: list[str] = []
    seen: set[str] = set()
    body = str(reply or "")
    for match in IRAB_CLAIM.finditer(body):
        window = body[max(0, match.start() - 60):match.end() + 60]
        if any(word in window for word in HEDGES):
            continue  # شرح غلطة شائعة، مش ادعاء
        role, case_word, marker = match.group(1), match.group(2), match.group(3) or ""
        case = CASE_WORDS.get(case_word, "")
        try:
            verdict = irab_position.check(role, case, marker)
        except irab_position.IrabError:
            continue
        if verdict["ok"] or verdict["text"] in seen:
            continue
        seen.add(verdict["text"])
        notes.append(verdict["text"])
    return notes


def graph_notes(question: str, reply: str) -> list[str]:
    """ملاحظة اتجاه مضاد لبيانات السؤال (لو السؤال فيه نقاط والرد فيه ادعاء)."""
    pairs = [(float(x), float(y)) for x, y in PAIR.findall(str(question or ""))]
    if len(pairs) < 2:
        return []
    body = str(reply or "")
    claimed = next((trend for word, trend in graph_read.TREND_WORDS.items()
                    if word in body), "")
    if not claimed:
        return []
    xs = [x for x, _y in pairs]
    ys = [y for _x, y in pairs]
    try:
        axes = graph_read.Axes(
            x_label="المحور الأفقي", y_label="المحور الرأسي",
            x_min=min(xs), x_max=max(xs) if max(xs) > min(xs) else min(xs) + 1,
            y_min=min(ys), y_max=max(ys) if max(ys) > min(ys) else min(ys) + 1,
            points=tuple(pairs))
        verdict = graph_read.check(axes, {"type": "trend", "direction": claimed})
    except graph_read.GraphError:
        return []
    return [] if verdict["ok"] else [verdict["text"]]


def transition_notes(reply: str) -> list[str]:
    """ملاحظة لما الرد ينتقل من مقدمة لنتيجة مش لازمة عنها (صيغ مدعومة بس)."""
    notes: list[str] = []
    for match in TRANSITION.finditer(str(reply or "")):
        premise = match.group(1).strip()
        conclusion = match.group(2).strip()
        premises = [part.strip() for part in re.split(r"\s+و\s+|،\s*", premise) if part.strip()]
        try:
            verdict = claim_transition.follows(premises, conclusion)
        except claim_transition.LogicError:
            continue
        if verdict["decided"] and not verdict["follows"]:
            notes.append("الانتقال مش لازم: " + verdict["text"])
    return notes


def notes(question: str, reply: str) -> list[dict]:
    """كل الملاحظات في قايمة واحدة: [{kind, text}] — فاضية لو الرد سليم."""
    found: list[dict] = []
    for text in chem_notes(reply):
        found.append({"kind": "chem", "text": text})
    for text in irab_notes(reply):
        found.append({"kind": "irab", "text": text})
    for text in graph_notes(question, reply):
        found.append({"kind": "graph", "text": text})
    for text in transition_notes(reply):
        found.append({"kind": "transition", "text": text})
    loop_note = reasoning_loop.note(reply)
    if loop_note:
        found.append({"kind": "loop", "text": loop_note})
    exception_note = counterexample.note_for(reply)
    if exception_note:
        found.append({"kind": "counterexample", "text": exception_note})
    for text in solution_domain.notes_in(reply):
        found.append({"kind": "domain", "text": text})
    edge_note = edge_cases.note_for(reply)
    if edge_note:
        found.append({"kind": "edge", "text": edge_note})
    for text in answer_consistency.notes_in(reply):
        found.append({"kind": "consistency", "text": text})
    return found
