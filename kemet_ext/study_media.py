"""ملخص درس من صفحة، استخراج جدول، رسم مراحل، ووضع خط واضح.

كل حاجة من نص محلي: مفيش رفع، ومفيش ادعاء إن الصورة اتفهمت من غير قراءة نصها.
"""
from __future__ import annotations

import re
from collections import Counter

from . import design

STOP = {"في", "من", "على", "عن", "إلى", "الى", "هو", "هي", "أن", "ان", "ما",
        "لا", "مع", "هذا", "هذه", "ذلك", "التي", "الذي", "كل", "بعد", "قبل"}


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[.؟!\n]+", text or "") if len(s.strip()) > 12]


def summarize(text: str, *, max_points: int = 5) -> dict:
    """تلخيص استخلاصي: أهم الجمل بنسبة تكرار كلماتها، مع مصدر كل نقطة."""
    sentences = _sentences(text)
    if not sentences:
        return {"points": [], "note": "النص قصير أوي على تلخيص", "source": ""}
    words = [w for w in re.findall(r"[\w\u0621-\u064A]+", text or "") if w not in STOP]
    freq = Counter(words)
    scored = []
    for index, sentence in enumerate(sentences):
        tokens = [w for w in re.findall(r"[\w\u0621-\u064A]+", sentence) if w not in STOP]
        score = sum(freq[w] for w in tokens) / max(1, len(tokens)) + (1.0 if index < 2 else 0)
        scored.append((score, index, sentence))
    scored.sort(key=lambda item: -item[0])
    chosen = sorted(scored[:max_points], key=lambda item: item[1])
    return {"points": [sentence[:200] for _score, _index, sentence in chosen],
            "note": "نقاط من نص الصفحة نفسها",
            "source": f"جملة {chosen[0][1] + 1} وما بعدها" if chosen else ""}


def extract_table(text: str) -> dict:
    """جدول من نص: سطور فيها فاصل واضح (تبويب أو عمودين مسافات أو |)."""
    rows: list[list[str]] = []
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        if "|" in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
        elif "\t" in line:
            cells = [c.strip() for c in line.split("\t")]
        else:
            cells = [c.strip() for c in re.split(r"\s{2,}", line.strip())]
        if len(cells) > 1:
            rows.append([c for c in cells if c])
    if len(rows) < 2:
        return {"found": False, "header": [], "rows": [], "note": "مفيش جدول واضح"}
    return {"found": True, "header": rows[0], "rows": rows[1:],
            "note": f"{len(rows) - 1} صف"}


def diagram_svg(title: str, stages: list[str], *, width: int = 1200,
                height: int = 400) -> str:
    """رسم مراحل بسيط: صناديق مرقّمة بسهم بينها."""
    items = [s.strip() for s in stages if s and s.strip()][:6]
    if not items:
        return ""
    bg, fg, accent, soft = design.THEMES["midnight"]
    unit = min(width, height)
    elements: list[dict] = [
        {"kind": "rect", "x": 0, "y": 0, "w": width, "h": height, "fill": bg,
         "radius": 0, "opacity": 1},
    ]
    if title:
        elements.append({"kind": "text", "x": width / 2, "y": unit * 0.16, "text": title,
                         "size": unit * 0.07, "font": "display", "fill": fg,
                         "anchor": "middle", "opacity": 1,
                         "rtl": design.has_arabic(title)})
    box_w = (width * 0.86) / len(items)
    gap = box_w * 0.12
    for index, item in enumerate(items):
        x = width * 0.07 + index * box_w + gap / 2
        elements.append({"kind": "rect", "x": x, "y": height * 0.38,
                         "w": box_w - gap, "h": height * 0.3,
                         "fill": soft, "radius": unit * 0.02, "opacity": 1})
        elements.append({"kind": "text", "x": x + (box_w - gap) / 2,
                         "y": height * 0.45, "text": str(index + 1),
                         "size": unit * 0.05, "font": "display", "fill": accent,
                         "anchor": "middle", "opacity": 1, "rtl": False})
        elements.append({"kind": "text", "x": x + (box_w - gap) / 2,
                         "y": height * 0.56, "text": item[:40],
                         "size": unit * 0.04, "font": "body", "fill": fg,
                         "anchor": "middle", "opacity": 1,
                         "rtl": design.has_arabic(item)})
    return design.to_svg(elements, width, height)


def clear_spec(title: str, subtitle: str = "") -> design.DesignSpec:
    """وضع الخط الواضح: خلفية فاتحة ونص كبير عالي التباين."""
    return design.DesignSpec(title=title, subtitle=subtitle, kind="post",
                             theme="daylight", template="center_bold")


def limits() -> dict[str, str]:
    return {
        "summary": "التلخيص استخلاصي من نص الصفحة؛ مش فهم للمعنى.",
        "table": "الجداول المصورة محتاجة قراءة نص نظيف قبل الاستخراج.",
        "diagram": "الرسم توضيحي بسيط، مش رسم بياني بالأرقام.",
    }
