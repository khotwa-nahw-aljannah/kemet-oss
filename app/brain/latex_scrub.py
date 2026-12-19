"""Arabic study assistant: LaTeX scrubber and answer deduplicator.

Raw LaTeX is unreadable to a student, and a doubled answer reads like a bug.
This module converts common math/chemistry LaTeX to readable text and removes
repeated copies of the same explanation or result.
"""

import re

SUBSCRIPT = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄",
    "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
    "+": "₊", "-": "₋", "(": "₍", ")": "₎",
}

SUPERSCRIPT = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻",
}


def _script(text, table):
    return "".join(table.get(ch, ch) for ch in text)


def scrub(text: str) -> str:
    text = text.replace("\\rightarrow", "→").replace("\\to", "→")
    text = text.replace("\\times", "×").replace("\\div", "÷")
    text = text.replace("\\cdot", "·").replace("\\pm", "±")
    text = text.replace("\\approx", "≈")
    text = text.replace("\\leq", "≤").replace("\\le", "≤")
    text = text.replace("\\geq", "≥").replace("\\ge", "≥")

    def _wrapper(match):
        return match.group(1)

    import re
    text = re.sub(r"\\(?:mathrm|text)\{([^{}]*)\}", _wrapper, text)

    # \frac{a}{b} -> a/b قبل شيل الباك-سلاش العام، وإلا بتطلع «frac{a}{b}».
    # (١٩ ديسمبر ٢٠٢٦ — الرد اللايف طلع «frac{الكتلة}{الكتلة المولية}».)
    for _ in range(3):
        text = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
                      r"\1/\2", text)
    text = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"√(\1)", text)

    def _sub(match):
        return _script(match.group(1), SUBSCRIPT)

    def _sup(match):
        return _script(match.group(1), SUPERSCRIPT)

    text = re.sub(r"_\{([^{}]*)\}", _sub, text)
    text = re.sub(r"\^\{([^{}]*)\}", _sup, text)
    text = re.sub(r"_(\S)", lambda m: _script(m.group(1), SUBSCRIPT), text)
    text = re.sub(r"\^(\S)", lambda m: _script(m.group(1), SUPERSCRIPT), text)

    text = text.replace("$", "")

    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r":(?=[A-Za-z0-9])", ": ", text)

    text = re.sub(r"\\([A-Za-z]+)", r"\1", text)

    return text


def _flat(text: str) -> str:
    return "".join(text.split())


def dedupe(text: str) -> str:
    """يشيل نص الرد المتكرر: النص كله = نفس الشرح مرتين.

    (١٩ ديسمبر ٢٠٢٦ — رد الكيمياء في الإنتاج كان الشرح والنتيجة مكررين
    حرفيًا، والطالب بيقرا نفس الفقرة مرتين ويفتكر التطبيق بايظ.)
    """
    body = str(text or "")
    if not body.strip():
        return body
    try:
        flat_all = _flat(body)
        if len(flat_all) < 60:
            return body
        cuts = [match.start() for match in re.finditer(r"\n", body)] + [len(body)]
        best = None
        for cut in cuts:
            first = _flat(body[:cut])
            rest = _flat(body[cut:])
            if len(first) < 30 or len(rest) < 30:
                continue
            # التكرار بيبدأ من الأول: الباقي لازم يطابق البداية (بفارق بسيط
            # في المسافات أو ذيل صغير في الآخر).
            shorter = min(len(first), len(rest))
            if rest[:shorter] != first[:shorter]:
                # الإعادة نادرًا بتبقى حرفية: الموديل بيعيد نفس الشرح بصياغة
                # قريبة. ٩٥٪ تشابه كفاية للحكم بالتكرار.
                # (١٩ ديسمبر ٢٠٢٦ — رد الكيمياء اتكرر بصياغة مختلفة شوية.)
                try:
                    from difflib import SequenceMatcher

                    ratio = SequenceMatcher(
                        None, first[:shorter], rest[:shorter]).ratio()
                except Exception:  # noqa: BLE001
                    continue
                if ratio < 0.95:
                    continue
            if abs(len(first) - len(rest)) > 0.15 * max(len(first), len(rest)):
                continue
            if best is None or cut < best:
                best = cut
        if best is not None:
            kept = body[:best].rstrip()
            return kept or body
        return body
    except Exception:  # noqa: BLE001 — التنضيف مايكسرش رد
        return body


def polish(text: str) -> str:
    try:
        return dedupe(scrub(text))
    except Exception:
        return text


def looks_like_math(text: str) -> bool:
    return any(tok in text for tok in ("$", "\\rightarrow", "_{", "^{", "\\times"))