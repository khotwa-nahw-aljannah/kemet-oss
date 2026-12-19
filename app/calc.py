"""Arithmetic from a question, worked out by the machine, not by the model.

A model asked to do the sums will sometimes get them wrong, and a wrong
number is worse than no answer. So the model is used only to say what to
compute: a short list of expressions, in order, that refer to earlier
results by number. Every expression is then evaluated here, by a reader
that accepts numbers, brackets, + - * / ** and nothing else. If the plan or
an expression does not pass, the answer is refused, exactly as before.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

MAX_STEPS = 8
MAX_EXPRESSION = 140
MAX_RESULT = 1e12

PLAN_PROMPT = """عندي مسألة من منهج ثانوي، وعايز خطوات الحساب بس.

المسألة: {question}

اكتب JSON فقط، بالشكل ده:
{{"steps": [{{"label": "اسم الخطوة بالعربي", "expr": "تعبير حسابي"}}], "answer_index": رقم الخطوة الأخيرة, "unit": "الوحدة"}}

قواعد صارمة:
- التعبير يحتوي أرقام وعمليات + - * / ** وأقواس فقط.
- لو محتاج نتيجة خطوة سابقة، اكتب @1 للخطوة الأولى و@2 للتانية... (رقم الخطوة).
- ممنوع أي كلام أو رموز تانية جوه التعبير.
- أقصى عدد خطوات 8.
- لو المسألة مش حسابية أو مش فاهم أرقامها، اكتب {{"steps": []}}."""


@dataclass
class Step:
    label: str
    expr: str
    value: float


class CalcRefused(Exception):
    pass


def _clean(expression: str) -> str:
    text = (expression or "").strip()
    if not text or len(text) > MAX_EXPRESSION:
        raise CalcRefused("expression is empty or too long")
    if not re.fullmatch(r"[0-9\s@.+\-*/()^eE]+", text):
        raise CalcRefused("expression has characters that are not arithmetic")
    return text.replace("^", "**")


def _tokenize(text: str) -> list[Any]:
    tokens: list[Any] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char.isspace():
            index += 1
            continue
        if char.isdigit() or char == ".":
            start = index
            while index < len(text) and (text[index].isdigit() or text[index] == "."):
                index += 1
            try:
                tokens.append(float(text[start:index]))
            except ValueError as exc:
                raise CalcRefused("a number did not parse") from exc
            continue
        # «**» لازم تتقرأ قبل «*» المفردة، وإلا بتتحول لنجمتين منفصلتين
        # والتعبير يفشل بـ"expected a number" (ده كان عيب حقيقي: الأس
        # عمره ما اشتغل).
        if text.startswith("**", index):
            tokens.append("**")
            index += 2
            continue
        if char in "+-*/()":
            tokens.append(char)
            index += 1
            continue
        raise CalcRefused("unexpected character")
    return tokens


def evaluate(expression: str, previous: list[float] | None = None) -> float:
    """Work out one expression. Only arithmetic reaches the calculator."""
    previous = previous or []
    text = _clean(expression)
    text = re.sub(
        r"@(\d+)",
        lambda m: repr(previous[int(m.group(1)) - 1])
        if 1 <= int(m.group(1)) <= len(previous)
        else "nan",
        text,
    )
    if "nan" in text:
        raise CalcRefused("a step refers to a step that does not exist")
    tokens = _tokenize(text)
    position = 0

    def peek() -> Any:
        return tokens[position] if position < len(tokens) else None

    def take() -> Any:
        nonlocal position
        token = peek()
        position += 1
        return token

    def factor() -> float:
        token = take()
        if token == "-":
            return -factor()
        if token == "+":
            return factor()
        if token == "(":
            value = expression_sum()
            if take() != ")":
                raise CalcRefused("a bracket was not closed")
            return value
        if isinstance(token, float):
            return token
        raise CalcRefused("expected a number")

    def power() -> float:
        base = factor()
        if peek() == "**":
            take()
            return base ** power()
        return base

    def term() -> float:
        value = power()
        while peek() in ("*", "/"):
            operator = take()
            right = power()
            if operator == "/" and right == 0:
                raise CalcRefused("division by zero")
            value = value * right if operator == "*" else value / right
        return value

    def expression_sum() -> float:
        value = term()
        while peek() in ("+", "-"):
            operator = take()
            right = term()
            value = value + right if operator == "+" else value - right
        return value

    try:
        result = expression_sum()
    except OverflowError as exc:  # 2**9999 مش رقم قابل للاستخدام
        raise CalcRefused("result is too big to be a usable number") from exc
    if position != len(tokens):
        raise CalcRefused("expression did not end where it should")
    if isinstance(result, int) and abs(result) > MAX_RESULT:
        raise CalcRefused("result is too big to be a usable number")
    if not math.isfinite(result) or abs(result) > MAX_RESULT:
        raise CalcRefused("result is not a usable number")
    return result


def parse_plan(raw: str) -> dict[str, Any]:
    """Read the model's plan, refusing anything that is not the shape asked for."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise CalcRefused("no JSON in the plan")
    try:
        plan = json.loads(text[start : end + 1])
    except ValueError as exc:
        raise CalcRefused("the plan is not JSON") from exc
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        raise CalcRefused("the plan has no steps")
    if len(steps) > MAX_STEPS:
        raise CalcRefused("the plan has too many steps")
    cleaned: list[dict[str, str]] = []
    for step in steps:
        if not isinstance(step, dict):
            raise CalcRefused("a step is not an object")
        expr = str(step.get("expr") or "").strip()
        label = " ".join(str(step.get("label") or "").split())[:60]
        cleaned.append({"label": label, "expr": expr})
    return {
        "steps": cleaned,
        "answer_index": int(plan.get("answer_index") or len(cleaned)),
        "unit": " ".join(str(plan.get("unit") or "").split())[:20],
    }


def run_plan(plan: dict[str, Any]) -> list[Step]:
    values: list[float] = []
    steps: list[Step] = []
    for item in plan["steps"]:
        value = evaluate(item["expr"], values)
        values.append(value)
        steps.append(Step(label=item["label"], expr=item["expr"], value=value))
    return steps


def _number(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def compose(question: str, plan: dict[str, Any], steps: list[Step]) -> str:
    """The worked answer: each step with its numbers, then the result."""
    index = plan.get("answer_index") or len(steps)
    index = min(max(index, 1), len(steps))
    lines = []
    for position, step in enumerate(steps, start=1):
        label = step.label or f"الخطوة {position}"
        # «@1» is how one step refers to an earlier one. On screen it is
        # replaced by the number it stands for, so the line reads as
        # arithmetic a student can follow.
        shown = re.sub(
            r"@(\d+)",
            lambda m: _number(steps[int(m.group(1)) - 1].value)
            if 1 <= int(m.group(1)) <= len(steps)
            else m.group(0),
            step.expr,
        )
        lines.append(f"{position}) {label}: {shown} = {_number(step.value)}")
    final = steps[index - 1].value
    unit = plan.get("unit") or ""
    tail = f"النتيجة: {_number(final)}" + (f" {unit}" if unit else "")
    return "\n".join(lines + [tail, "(محسوبة خطوة بخطوة)"])


async def solve(
    question: str,
    ask: Callable[[str], Awaitable[str]],
) -> str | None:
    """The worked answer, or None when the plan or the arithmetic is refused."""
    try:
        # أرقام عربية ومتغيرات عربية بتلخبط المخطِّط: «٢س + ٥ = ١٧» كان بيرجع
        # خطة فاضية. بنوحّدها قبل ما نبعت السؤال. (١٦ ديسمبر ٢٠٢٦)
        normalised = question.strip()
        for arabic, latin in zip("٠١٢٣٤٥٦٧٨٩", "0123456789"):
            normalised = normalised.replace(arabic, latin)
        for arabic_var, latin_var in (("س", "x"), ("ص", "y")):
            normalised = normalised.replace(arabic_var, latin_var)
        raw = await ask(PLAN_PROMPT.format(question=normalised))
        plan = parse_plan(raw)
        steps = run_plan(plan)
    except CalcRefused:
        return None
    except Exception:  # a broken model call must never break the reply
        return None
    return compose(question, plan, steps)


NUMERIC_WORDS = ("احسب", "أوجد", "اوجد", "كم", "ما مقدار", "المقدار", "معدل", "السرعة", "الكتلة")


def looks_numeric(question: str) -> bool:
    """Does this question ask for a number worked out from numbers?"""
    text = (question or "").strip()
    if not re.search(r"[0-9٠-٩]", text):
        return False
    return any(word in text for word in NUMERIC_WORDS)
