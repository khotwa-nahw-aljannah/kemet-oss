"""مقارن ترتيب الاستدلال + سجل موضع الخلاف (حصاد ChatGPT #2622 + #2625).

المشكلة: مزوّدان يوصلوا لنفس النتيجة بخطوات متناقضة، أو التحقق ينتهي بتعارض من
غير ما نعرف فين بدأ. الحل: مقارنة حتمية بين تسلسل خطوتين، وأول موضع افتراق.
"""
from __future__ import annotations

import re

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class TraceError(ValueError):
    """تسلسل خطوات مش مفهوم."""


def _norm(step: str) -> str:
    body = str(step or "").translate(DIGITS).lower()
    body = re.sub(r"[\u064B-\u0652\u0640]", "", body)
    body = re.sub(r"[^\w\u0621-\u064A]+", " ", body)
    return re.sub(r"\s+", " ", body).strip()


def first_divergence(left: list[str], right: list[str]) -> dict:
    """أول خطوة بيختلف فيها التسلسلان، ومكانها."""
    a = [_norm(step) for step in (left or [])]
    b = [_norm(step) for step in (right or [])]
    if not a or not b:
        raise TraceError("لازم تسلسلين فيهم خطوات")
    for index in range(min(len(a), len(b))):
        if a[index] != b[index]:
            return {"diverged": True, "index": index,
                    "left": left[index], "right": right[index],
                    "same_before": index,
                    "text": (f"الخلاف بدأ من الخطوة {index + 1}: "
                             f"«{left[index]}» مقابل «{right[index]}»")}
    if len(a) != len(b):
        index = min(len(a), len(b))
        longer = left if len(a) > len(b) else right
        return {"diverged": True, "index": index, "left": left[index] if index < len(a) else "",
                "right": right[index] if index < len(b) else "", "same_before": index,
                "text": (f"الخطوات متفقة لحد {index}، وبعدها واحد بس كمل: "
                         f"«{longer[index]}»")}
    return {"diverged": False, "index": -1, "same_before": len(a),
            "text": "التسلسلان متطابقين خطوة بخطوة."}


NUMBER_AT_END = re.compile(r"(-?\d+(?:\.\d+)?)(?!.*\d)")


def _result(step: str) -> str:
    """النتيجة من آخر خطوة: آخر رقم لو فيه رقم، وإلا النص المطبَّع كله."""
    body = str(step or "").translate(DIGITS)
    numbers = NUMBER_AT_END.findall(body)
    if numbers:
        return numbers[-1]
    return _norm(body)


def same_conclusion(left: list[str], right: list[str]) -> bool:
    """هل آخر خطوة (النتيجة) واحدة في التسلسلين؟

    المقارنة بالأرقام لو الطرفين بينتهوا برقم (عشان اختلاف الصياغة مايبقاش
    خلاف نتيجة)، وإلا بالنص.
    """
    if not left or not right:
        raise TraceError("لازم تسلسلين فيهم خطوات")
    return _result(left[-1]) == _result(right[-1])


def compare(left: list[str], right: list[str]) -> dict:
    """مقارنة كاملة: نفس النتيجة؟ وفين اختلف الترتيب؟"""
    diff = first_divergence(left, right)
    same = same_conclusion(left, right)
    verdict = ("نفس النتيجة بخطوات مختلفة" if same and diff["diverged"] else
               "نفس النتيجة بنفس الخطوات" if same else
               "نتيجتين مختلفتين")
    return {"same_conclusion": same, "divergence": diff, "verdict": verdict,
            "text": f"{verdict}. {diff['text']}"}


def dispute_log(left: list[str], right: list[str], *, topic: str = "") -> dict:
    """سجل موضع الخلاف: النقطة اللي اتفرّع منها الاختلاف، جاهزة للتسجيل."""
    diff = first_divergence(left, right)
    return {"topic": str(topic or "")[:200], "index": diff["index"],
            "left_step": diff.get("left", ""), "right_step": diff.get("right", ""),
            "same_before": diff["same_before"], "text": diff["text"]}
