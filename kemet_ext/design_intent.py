"""من رسالة عربية لملف تصميم جاهز، في خطوة واحدة.

`design.py` بيرسم؛ الملف ده بيقرر إن الرسالة طالبة تصميم فعلًا، ويطلّع
الملف والكلام اللي بيتبعت معاه. مفيش شبكة، ومفيش حساب، ومفيش ادعاء:
لو مفيش خط عربي بنقول إن الملف SVG، ولو الطلب مش واضح بنسأل.
"""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field

from . import design

DESIGN_MARKERS = (
    "اعمل لي تصميم", "اعملي تصميم", "اعمل تصميم", "صمم لي", "صمملي", "صممني",
    "اعمل لي بوستر", "اعمل لي ستوري", "اعمل لي بوست", "اعمل لي ثمبنيل",
    "اعمل لي بانر", "اعمل لي غلاف", "اعمل لي سلايد", "اعمل لي كارت",
    "ثمبنيل", "بوستر", "بانر", "غلاف", "تصميم", "design me", "make a design",
)

# كلام عن التصميم من غير طلب تنفيذ، بيتساب للموديل.
QUESTION_WORDS = ("إزاي", "ازاي", "ليه", "ليه؟", "يعني إيه", "ايه معنى",
                  "how do i", "what is", "explain")


@dataclass(frozen=True)
class DesignResult:
    ok: bool
    caption: str
    mime: str = ""
    data: bytes = b""
    filename: str = ""
    path: str = ""
    info: dict = field(default_factory=dict)


def is_design_request(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low:
        return False
    if any(word in low for word in QUESTION_WORDS):
        return False
    return any(marker in low for marker in DESIGN_MARKERS)


def _slug(text: str, kind: str) -> str:
    ascii_bits = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:6]
    base = f"{kind}-{ascii_bits}" if ascii_bits else f"{kind}"
    return f"{base[:40]}-{digest}"


def caption_for(spec: design.DesignSpec, mime: str) -> str:
    label = design.SIZE_LABELS.get(spec.kind, spec.kind)
    head = f"جاهز: {label}"
    if spec.kicker:
        head += f" — {spec.kicker}"
    if spec.title:
        head += f" — «{spec.title}»"
    if mime != "image/png":
        head += ". الملف SVG لأن مفيش خط عربي على الجهاز"
    return head


def handle(text: str, *, out_dir: str | None = None, footer: str = "كيميت") -> DesignResult:
    """ينفّذ الطلب ويرجّع الملف. لو الطلب مش تصميم، ok=False."""
    if not is_design_request(text):
        return DesignResult(False, "")
    spec = design.parse_brief(text, footer=footer)
    if not spec.title.strip() or (spec.title.strip() == "تصميم" and not spec.subtitle):
        return DesignResult(False, "قولّي التصميم عن إيه وأنا أعمله.")

    data, mime = design.render(spec)
    result = DesignResult(
        ok=True,
        caption=caption_for(spec, mime),
        mime=mime,
        data=data,
        filename=_slug(spec.title, spec.kind) + (".png" if mime == "image/png" else ".svg"),
        info=design.describe(spec),
    )
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, result.filename)
        with open(path, "wb") as handle_out:
            handle_out.write(data)
        result = DesignResult(**{**result.__dict__, "path": path})
    return result
