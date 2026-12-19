"""حساب بسيط بيتحسب بالكود، مش بالموديل.

١٨ ديسمبر ٢٠٢٦: «٢٥٠٠ ناقص ٣٧٪ كام؟» الموديل ردّ بإعادة السؤال. الرقم
المحسوب مش رأي، فبنحسبه هنا وبنسلّمه للطالب في سطر واحد.
"""

from __future__ import annotations

import re

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

_SPENT_PERCENT = re.compile(
    r"(?P<a>\d+(?:\.\d+)?)\s*(?:جنيه|ج\.م)?\s*(?:و\s*)?(?:صرفت|دفعت|اتصرف|خرج)\s*(?P<b>\d+(?:\.\d+)?)\s*%"
)
_PERCENT_OFF = re.compile(
    r"(?P<a>\d+(?:\.\d+)?)\s*(?:ناقص|طرح|خصم)\s*(?P<b>\d+(?:\.\d+)?)\s*%"
)
_PERCENT_ON = re.compile(
    r"(?P<a>\d+(?:\.\d+)?)\s*(?:زايد|زائد|زيادة|اضف|أضف)\s*(?P<b>\d+(?:\.\d+)?)\s*%"
)
_PERCENT_OF = re.compile(
    r"(?P<b>\d+(?:\.\d+)?)\s*%\s*(?:من|منين)\s*(?P<a>\d+(?:\.\d+)?)"
)
_TIMES = re.compile(
    r"(?P<a>\d+(?:\.\d+)?)\s*(?:في|×|\*)\s*(?P<b>\d+(?:\.\d+)?)(?!\s*%)"
)
_DIVIDE = re.compile(
    r"(?P<a>\d+(?:\.\d+)?)\s*(?:مقسوم(?:\s*على)?|÷|/)\s*(?P<b>\d+(?:\.\d+)?)"
)
_MINUS = re.compile(r"(?P<a>\d+(?:\.\d+)?)\s*(?:ناقص|-)\s*(?P<b>\d+(?:\.\d+)?)(?!\s*%)")
_PLUS = re.compile(r"(?P<a>\d+(?:\.\d+)?)\s*(?:زايد|زائد|\+)\s*(?P<b>\d+(?:\.\d+)?)(?!\s*%)")


_CURRENCY = re.compile(r"\s*(?:جنيه|ج\.م|ريال|درهم|دولار|يورو|ألف|الف|آلاف|ألاف)\s*")

_PERCENT_WORDS = re.compile(r"(?:في|ب|ف)\s*الميه|في المية|بالمية|فالميه|٪")


def _clean(text: str) -> str:
    """النص كأرقام إنجليزي وعلامة ٪ واحدة.

    ١٨ ديسمبر ٢٠٢٦: «احسبلى ١٧٪ من ٣٤٠٠» و«١٠٠٠ جنيه ناقص ٢٥ فالميه كام»
    كانوا بيرجعوا «دورت وملقيتش مصدر» لأن الأنماط بتقرا `%` بس، والطالب
    بيكتب ٪ أو «فالميه». الرقم اللي بيتحسب مايتحسبش بالطريقة اللي كتبها.
    """
    body = " ".join((text or "").translate(_DIGITS).split())
    body = body.replace("٪", "%")
    body = _PERCENT_WORDS.sub("%", body)
    # «١٠٠٠ جنيه ناقص ٢٥٪» الرقم والعملية بينهم كلمة عملة، والأنماط بتدور
    # على الرقم ورا العملية على طول. العملة مش جزء من الحساب.
    return " ".join(_CURRENCY.sub(" ", body).split())


def _tidy(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.2f}"


def solve(text: str) -> str | None:
    """سطر الحساب جاهز، أو None لو مش حساب بسيط."""
    body = _clean(text)
    if not body:
        return None
    spent = _SPENT_PERCENT.search(body)
    if spent:
        a, b = float(spent["a"]), float(spent["b"])
        return f"{_tidy(a)} ناقص {_tidy(b)}٪ = {_tidy(a - a * b / 100)}."
    match = _PERCENT_OFF.search(body)
    if match:
        a, b = float(match["a"]), float(match["b"])
        return f"{_tidy(a)} ناقص {_tidy(b)}٪ = {_tidy(a - a * b / 100)}."
    match = _PERCENT_ON.search(body)
    if match:
        a, b = float(match["a"]), float(match["b"])
        return f"{_tidy(a)} زايد {_tidy(b)}٪ = {_tidy(a + a * b / 100)}."
    match = _PERCENT_OF.search(body)
    if match:
        a, b = float(match["a"]), float(match["b"])
        return f"{_tidy(b)}٪ من {_tidy(a)} = {_tidy(a * b / 100)}."
    for pattern, symbol, apply in (
        (_TIMES, "×", lambda a, b: a * b),
        (_DIVIDE, "÷", lambda a, b: a / b if b else None),
        (_MINUS, "-", lambda a, b: a - b),
        (_PLUS, "+", lambda a, b: a + b),
    ):
        match = pattern.search(body)
        if not match:
            continue
        a, b = float(match["a"]), float(match["b"])
        value = apply(a, b)
        if value is None:
            return None
        return f"{_tidy(a)} {symbol} {_tidy(b)} = {_tidy(value)}."
    return None
