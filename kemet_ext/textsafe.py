"""تنضيف شكل النص للماسنجر من غير ما يلمس الكود.

الماسنجر بيعرض `**` و`_` حرفيًا، فبنشيلهم. بس الكود مش كلام: لو المساحة
جوه ``` ``` أو `…` أو فيها <= أو !=، بنسيبها زي ما هي. الكود اللي اتغيّر
بيبقى كود غلط، وده أسوأ من علامة زيادة.
"""
from __future__ import annotations

import re

PROTECTED = re.compile(r"```.*?```|`[^`\n]+`", re.DOTALL)
CODE_OPERATORS = ("<=", ">=", "!=", "==", "->", "=>", "**", "//", "&&", "||")


def split_protected(text: str) -> list[tuple[bool, str]]:
    """يرجّع أجزاء: (محمي؟, النص)."""
    parts: list[tuple[bool, str]] = []
    last = 0
    for match in PROTECTED.finditer(text or ""):
        if match.start() > last:
            parts.append((False, text[last:match.start()]))
        parts.append((True, match.group(0)))
        last = match.end()
    if last < len(text or ""):
        parts.append((False, text[last:]))
    return parts


def clean(text: str) -> str:
    """يشيل علامات الماركداون من الكلام العادي بس."""
    out: list[str] = []
    for protected, piece in split_protected(text or ""):
        if protected:
            out.append(piece)
            continue
        cleaned = piece.replace("**", "").replace("__", "")
        cleaned = re.sub(r"(?<![\w])_+|_+(?![\w])", "", cleaned)
        cleaned = re.sub(r"(?<![\w])\*(?!\*)", "", cleaned)
        cleaned = cleaned.replace("###", "").replace("##", "").replace("# ", "")
        out.append(cleaned)
    return "".join(out)


def has_code(text: str) -> bool:
    return bool(PROTECTED.search(text or ""))


def preserves_code(original: str, cleaned: str) -> bool:
    """كل جزء محمي في الأصل لازم يفضل حرف بحرف في الناتج."""
    for protected, piece in split_protected(original or ""):
        if protected and piece not in cleaned:
            return False
    return True


def operators_intact(original: str, cleaned: str) -> bool:
    """المعاملات اللي جوه الكود بس هي اللي بتتحسب — الكلام العادي مش كود."""
    code_original = "".join(piece for protected, piece in split_protected(original or "") if protected)
    for op in CODE_OPERATORS:
        if code_original.count(op) > cleaned.count(op):
            return False
    return True


MAX_CHUNK = 3500


MAX_CHUNKS = 400           # سقف أمان متسق مع طول النص: ٢٠٠٠٠ ÷ ٥٠
MAX_TOTAL_CHARS = 20_000   # رد أطول من كده بيتقصّر بحد واضح، مش بيتبعت كله


def split_long(text: str, limit: int = MAX_CHUNK, *, max_chunks: int = MAX_CHUNKS,
               max_total: int = MAX_TOTAL_CHARS) -> list[str]:
    """الرد الطويل بيتقسّم على حدود السطور — مش بيتقطع في نص كلمة."""
    body = text or ""
    truncated = len(body) > max_total
    if truncated:
        window = body[:max_total]
        cut = window.rfind(" ")
        body = (window[:cut] if cut > 0 else window).rstrip()
    if len(body) <= limit:
        return [body] if body else []
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for line in body.splitlines(keepends=True):
        if len(line) > limit:
            if current:
                chunks.append("".join(current))
                current, size = [], 0
            # سطر أطول من الحد: بنقطع عند مسافة، مش في نص كلمة
            rest = line
            while len(rest) > limit:
                cut = rest.rfind(" ", 0, limit)
                cut = cut if cut > 0 else limit
                chunks.append(rest[:cut].rstrip())
                rest = rest[cut:].lstrip()
            if rest:
                chunks.append(rest)
            continue
        if size + len(line) > limit:
            chunks.append("".join(current))
            current, size = [], 0
        current.append(line)
        size += len(line)
    if current:
        chunks.append("".join(current))
    kept = [c for c in chunks if c][:max_chunks]
    if truncated:
        # الملاحظة بتتبعت لوحدها في الآخر، مش جوه آخر جزء ممكن يتقص
        kept.append("(الباقي أطول من إنه يتبعت هنا — قولّي أكمّل منه إيه.)")
    return kept
