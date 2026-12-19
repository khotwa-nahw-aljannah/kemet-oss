"""محقق الحالات الطرفية (حصاد ChatGPT #2651).

المشكلة: الموديل يقول «صحيحة لكل قيمة» وفيها قيمة بتكسر التعبير (قسمة على صفر،
جذر سالب). الحل: كشف التعبير والقيم اللي بتكسره، وسطر تصحيح.
"""
from __future__ import annotations

import re

DIVISION = re.compile(r"/\s*\(?\s*([a-zA-Z])")
SQRT = re.compile(r"(?:√|sqrt\s*\(?)\s*([a-zA-Z])")
UNIVERSAL = ("لكل", "لأي", "لاي", "دايماً", "دائماً", "كل قيم", "جميع قيم")


def risky_values(expression: str) -> list[dict]:
    """القيم اللي بتكسر التعبير: صفر للمقام، وسالب تحت الجذر."""
    body = str(expression or "")
    risks: list[dict] = []
    for match in DIVISION.finditer(body):
        variable = match.group(1)
        risks.append({"variable": variable, "value": 0,
                      "reason": f"القسمة على {variable} ممنوعة عند {variable} = 0"})
    for match in SQRT.finditer(body):
        variable = match.group(1)
        risks.append({"variable": variable, "value": 0,
                      "reason": f"الجذر التربيعي لـ{variable} مش معرف لو {variable} سالب"})
    return risks


def note_for(reply: str) -> str:
    """ملاحظة لو الرد بيعمّم تعبير عليه استثناء."""
    body = str(reply or "")
    if not any(word in body for word in UNIVERSAL):
        return ""
    risks = risky_values(body)
    if not risks:
        return ""
    parts = []
    for risk in risks:
        if risk["reason"] not in parts:
            parts.append(risk["reason"])
    return ("التعميم ناقص: " + "، و".join(parts) +
            " — لازم تستثنيها قبل ما تقول «لكل قيمة».")
