"""تلخيص مستندات كبيرة على أجزاء — عشان الملف كله يتقرا بدل ما يتقص.

المشكلة: `extract` بيقص عند ١٢ ألف حرف، فملف مذاكرة ٦٠ ألف حرف بيتقرا منه
الخُمس والموديل مايعرفش إن فيه باقي. الحل: تقسيم على فقرات، تلخيص كل جزء،
وبعدين تلخيص الملخصات — فالنداء الأخير يشوف ملخصات صغيرة مش النص كله.
"""

from __future__ import annotations

import re

PART_CHARS = 6000
SMALL_DOC_CHARS = 6000
MAX_PARTS = 24
MAX_DOC_CHARS = 240_000
PART_PROMPT = (
    "لخّص الجزء ده من مادة دراسية في ٥ نقاط قصيرة. "
    "ماتضيفش أي معلومة مش موجودة في النص، ولو الجزء ناقص قول إنه ناقص."
)
FINAL_PROMPT = (
    "دي ملخصات أجزاء من مستند واحد. اعمل منها ملخص مذاكرة واحد مرتّب "
    "في نقاط، وحافظ على الأرقام والأحكام زي ما هي."
)


def split_text(text: str, part_chars: int = PART_CHARS) -> list[str]:
    """بيقسّم على حدود فقرات/جمل — ممنوع يقطع كلمة في نصها."""
    body = str(text or "").strip()
    if not body:
        return []
    if len(body) <= part_chars:
        return [body]
    pieces: list[str] = []
    current = ""
    for paragraph in re.split(r"\n{1,}", body):
        block = paragraph.strip()
        if not block:
            continue
        if len(block) > part_chars:
            for sentence in re.split(r"(?<=[.؟!؛])\s+", block):
                if len(current) + len(sentence) + 1 > part_chars and current:
                    pieces.append(current.strip())
                    current = ""
                current += sentence + " "
            continue
        if len(current) + len(block) + 1 > part_chars and current:
            pieces.append(current.strip())
            current = ""
        current += block + "\n"
    if current.strip():
        pieces.append(current.strip())
    return pieces


async def summarise(text: str, summariser, *, part_chars: int = PART_CHARS,
                    max_parts: int = MAX_PARTS, on_part=None) -> dict:
    """تلخيص على أجزاء. `summariser(نص, تعليمات)` بترجّع نص الملخص."""
    parts = split_text(text, part_chars=part_chars)
    truncated_doc = False
    if len(parts) > max_parts:
        parts = parts[:max_parts]
        truncated_doc = True
    if not parts:
        return {"summary": "", "parts": 0, "failed": 0, "part_summaries": [],
                "chars_in": 0, "doc_truncated": False}

    summaries: list[str] = []
    failed = 0
    for index, part in enumerate(parts, start=1):
        try:
            piece = await summariser(part, PART_PROMPT)
        except Exception:  # noqa: BLE001 — جزء واقع مايوقفش المستند
            failed += 1
            piece = ""
        piece = str(piece or "").strip()
        if piece:
            summaries.append(f"[{index}] {piece}")
        if on_part is not None:
            on_part(index, len(parts))

    if not summaries:
        return {"summary": "", "parts": len(parts), "failed": failed,
                "part_summaries": [], "chars_in": sum(len(p) for p in parts),
                "doc_truncated": truncated_doc}

    combined = "\n".join(summaries)
    try:
        final = await summariser(combined, FINAL_PROMPT)
    except Exception:  # noqa: BLE001 — لو التلخيص النهائي وقع، بنرجّع الملخصات
        final = combined
    return {
        "summary": str(final or combined).strip(),
        "parts": len(parts),
        "failed": failed,
        "part_summaries": summaries,
        "chars_in": sum(len(part) for part in parts),
        "reduce_chars": len(combined),
        "doc_truncated": truncated_doc,
    }


def note(result: dict, *, name: str = "الملف") -> str:
    """سطر عربي يبان للمستخدم: إيه اللي حصل بالظبط."""
    parts = int(result.get("parts") or 0)
    if not parts:
        return f"{name}: مفيش نص أقدر ألخّصه."
    failed = int(result.get("failed") or 0)
    bits = [f"{name} كبير ({result.get('chars_in', 0):,} حرف) — لخّصته على {parts} أجزاء"]
    if failed:
        bits.append(f"{failed} جزء مش قادر أقراه")
    if result.get("doc_truncated"):
        bits.append(f"وقفت عند أول {MAX_PARTS} جزء")
    return " · ".join(bits)


def model_summariser():
    """بيلفّ أول مزوّد شغّال في دالة تلخيص. بيرمي لو مفيش مزوّد."""
    async def _run(part: str, instruction: str) -> str:
        from app import model_registry

        entries = model_registry.usable()
        if not entries:
            raise RuntimeError("مفيش مزوّد موديل متاح للتلخيص")
        provider = model_registry.build(entries[0])
        text = ""
        async for piece in provider.stream([
            {"role": "system", "text": instruction},
            {"role": "user", "text": part},
        ]):
            text += piece
        return text

    return _run
