"""التصميم المحلي: بوسترات وثمبنيل وصور سوشيال من نص، من غير أي حساب.

القرار: مفيش ربط كانفا. كانفا موجودة في كتالوج الأدوات كأداة موثّقة بس،
ومن غير تكامل ولا OAuth ولا أي مفتاح. اللي بيشتغل هنا كله محلي: نفس
المدخل بيدي نفس المخرج، ومن غير شبكة.

الطريقة: التصميم بيتوصف مرة واحدة كعناصر (مستطيل/دايرة/نص) بإحداثيات
نسبية، وبعدين بيتحوّل SVG أو PNG من نفس العناصر. عشان كده الاتنين
بيطلعوا بنفس الشكل، وأي اختبار على التخطيط بيغطي الاتنين.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from html import escape

# ---------------------------------------------------------------- كانفا

CANVA_STATUS = {
    "integrated": False,
    "reason": "قرار صاحب الحساب: تصميم محلي بس، ومفيش OAuth ولا مفاتيح",
    "catalog": "docs/TOOLS.csv",
}


@dataclass(frozen=True)
class Provider:
    name: str
    needs_account: bool
    free: bool | None
    note: str = ""


PROVIDERS: tuple[Provider, ...] = (
    Provider("local", False, True, "الرسم عندنا: من غير حساب، من غير شبكة"),
    Provider("canva", True, None,
             "موثّقة في الكتالوج بس؛ مش متكاملة بقرار صاحب الحساب"),
)

# ---------------------------------------------------------------- مقاسات

SIZES: dict[str, tuple[int, int]] = {
    "post": (1080, 1080),
    "story": (1080, 1920),
    "status": (1080, 1920),
    "thumbnail": (1280, 720),
    "wide": (1200, 630),
    "cover": (1640, 856),
    "banner": (2560, 1440),
    "slide": (1920, 1080),
    "poster": (2480, 3508),
    "a4": (2480, 3508),
    "square_small": (600, 600),
}

SIZE_LABELS = {
    "post": "بوست مربّع ١:١",
    "story": "ستوري ٩:١٦",
    "status": "ستاتس واتساب ٩:١٦",
    "thumbnail": "ثمبنيل يوتيوب ١٦:٩",
    "wide": "بانر عريض",
    "cover": "غلاف فيسبوك",
    "banner": "بانر قناة كبيرة",
    "slide": "سلايد عرض ١٦:٩",
    "poster": "بوستر A4 للطباعة",
    "a4": "ورقة A4",
    "square_small": "مربّع صغير",
}

_SIZE_WORDS = (
    ("status", ("ستاتس", "status", "واتس")),
    ("story", ("ستوري", "ستورى", "story", "ريلز", "reel")),
    ("thumbnail", ("ثمبنيل", "ثامبنيل", "thumbnail", "يوتيوب", "youtube")),
    ("banner", ("بانر قناة", "channel art")),
    ("cover", ("غلاف", "cover", "فيسبوك", "facebook")),
    ("slide", ("سلايد", "slide", "عرض تقديمي", "presentation")),
    ("wide", ("بانر", "banner", "لينكد", "linkedin", "تويتر", "twitter")),
    ("poster", ("بوستر", "poster", "ملصق")),
    ("a4", ("A4", "a4", "ورقة")),
    ("square_small", ("صغير", "small")),
    ("post", ("بوست", "post")),
)

# ---------------------------------------------------------------- ثيمات

THEMES: dict[str, tuple[str, str, str, str]] = {
    "midnight": ("#0B1020", "#F5F7FF", "#4C7DFF", "#1B2440"),
    "daylight": ("#FFFFFF", "#101828", "#2563EB", "#EEF2FF"),
    "emerald": ("#052E2B", "#ECFDF5", "#34D399", "#0B4740"),
    "royal": ("#1E1B4B", "#EEF2FF", "#A78BFA", "#312E81"),
    "sand": ("#FBF7EF", "#2B2118", "#C2410C", "#F1E4D0"),
    "graphite": ("#111113", "#FAFAFA", "#FACC15", "#232326"),
    "rose": ("#3B0A1F", "#FFF1F5", "#FB7185", "#5B1030"),
}

THEME_LABELS = {
    "midnight": "ليلي",
    "daylight": "نهاري",
    "emerald": "أخضر",
    "royal": "بنفسجي",
    "sand": "رملي",
    "graphite": "جرافيت",
    "rose": "وردي",
}

_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
_ARABIC = re.compile(r"[\u0621-\u064A]")

# ---------------------------------------------------------------- خطوط

FONT_DIRS = ("/usr/share/fonts/truetype/noto", "/usr/share/fonts/truetype")

FONT_FILES: dict[str, tuple[str, ...]] = {
    "display": ("NotoSansArabic-Black.ttf", "NotoSansArabic-ExtraBold.ttf",
                "NotoSansArabic-Bold.ttf"),
    "display_alt": ("NotoKufiArabic-Bold.ttf", "NotoSansArabic-Bold.ttf"),
    "body": ("NotoSansArabic-Regular.ttf", "NotoSansArabic-Medium.ttf"),
    "body_strong": ("NotoSansArabic-SemiBold.ttf", "NotoSansArabic-Bold.ttf"),
    "quote": ("NotoNaskhArabic-SemiBold.ttf", "NotoNaskhArabic-Bold.ttf",
              "NotoSansArabic-SemiBold.ttf"),
}

_FONT_CACHE: dict[str, str | None] = {}


def has_arabic(text: str) -> bool:
    return bool(_ARABIC.search(text or ""))


_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
_LATIN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def arabic_digits(text: str) -> str:
    """٥٠ مش 50: الأرقام في نص عربي بتتكتب هندية."""
    return (text or "").translate(_DIGITS)


def latin_digits(text: str) -> str:
    return (text or "").translate(_LATIN_DIGITS)


def localize(text: str) -> str:
    """نص عربي: أرقام هندية ونسبة عربية. نص لاتيني: زي ما هو."""
    if not has_arabic(text):
        return text
    return arabic_digits(text).replace("%", "٪")


def font_path(role: str = "display") -> str | None:
    """أول ملف خط موجود للدور المطلوب. None لو مفيش ولا واحد."""
    if role in _FONT_CACHE:
        return _FONT_CACHE[role]
    found: str | None = None
    for name in FONT_FILES.get(role, ()):
        for directory in FONT_DIRS:
            candidate = os.path.join(directory, name)
            if os.path.exists(candidate):
                found = candidate
                break
        if found:
            break
    _FONT_CACHE[role] = found
    return found


def fonts_available() -> bool:
    return all(font_path(role) for role in ("display", "body"))


# ---------------------------------------------------------------- المواصفات

DEFAULT_THEME = "midnight"


@dataclass(frozen=True)
class DesignSpec:
    title: str
    subtitle: str = ""
    meta: tuple[str, ...] = ()
    kicker: str = ""
    footer: str = ""
    kind: str = "post"
    theme: str = DEFAULT_THEME
    palette: tuple[str, str, str, str] | None = None
    template: str = "center_bold"

    @property
    def size(self) -> tuple[int, int]:
        return SIZES[self.kind]

    @property
    def colors(self) -> tuple[str, str, str, str]:
        return self.palette or THEMES[self.theme]


_TEMPLATE_WORDS = (
    ("sale_badge", ("خصم", "تخفيض", "عرض خاص", "sale", "offer", "discount", "٪", "%")),
    ("lesson_card", ("درس", "محاضرة", "كورس", "شرح", "حصة", "lesson", "course", "مراجعة")),
    ("event_poster", ("ورشة", "حدث", "مؤتمر", "ندوة", "حفل", "افتتاح", "event",
                      "workshop", "webinar", "meetup")),
    ("quote_card", ("اقتباس", "مقولة", "quote")),
)

_KIND_TEMPLATE = {
    "poster": "corner_arc",
    "a4": "corner_arc",
    "story": "split_band",
    "status": "split_band",
    "thumbnail": "corner_arc",
    "banner": "corner_arc",
    "slide": "lesson_card",
}


def pick_kind(text: str) -> str:
    low = (text or "").lower()
    for kind, words in _SIZE_WORDS:
        if any(word in low for word in words):
            return kind
    return "post"


def pick_template(text: str, kind: str) -> str:
    low = (text or "").lower()
    for template, words in _TEMPLATE_WORDS:
        if any(word in low for word in words):
            return template
    return _KIND_TEMPLATE.get(kind, "center_bold")


def pick_theme(text: str, colors: list[str]) -> str:
    low = (text or "").lower()
    for name, label in THEME_LABELS.items():
        if name in low or label in low:
            return name
    if colors:
        return DEFAULT_THEME
    return DEFAULT_THEME


_SIZE_PREFIXES = tuple(
    sorted({word for _, words in _SIZE_WORDS for word in words}, key=len, reverse=True)
)
_TEMPLATE_PREFIXES = tuple(
    sorted({word for _, words in _TEMPLATE_WORDS for word in words}, key=len, reverse=True)
)
_FILLERS = ("اعمل لي تصميم", "اعمل تصميم", "اعمل لي", "اعمللى", "اعمل لى",
            "صمم لي", "صمملى", "صمم", "design me a", "design me", "make me a",
            "make me", "create a", "create")


_SEPARATORS = (":", "-", "—", "،", "–")


def _clean_part(part: str) -> tuple[str, str]:
    """يشيل «اقتباس:» أو «ستوري» من أول الجزء، ويرجّع (الباقي، الkicker)."""
    text = part.strip()
    low = text.lower()
    for word in _TEMPLATE_PREFIXES:
        if low.startswith(word.lower()):
            after = text[len(word):len(word) + 1]
            if after and after in _SEPARATORS:
                return text[len(word):].lstrip(" :-—،–").strip(" .,:،؛-"), word
    for word in _SIZE_PREFIXES:
        if low.startswith(word.lower()):
            rest = text[len(word):].strip(" :-—،–")
            if rest:
                if len(rest.split()) == 1 and rest.startswith("ل") and len(rest) > 3:
                    rest = rest[1:]
                head, sep, tail = rest.partition(":")
                if sep and head.strip() and len(head.split()) <= 2 and tail.strip():
                    return tail.strip(" .,:،؛-"), (word + " " + head.strip()).strip()
                return rest.strip(" .,:،؛-"), word
            if low.strip() == word.lower():
                return "", word
    return text.strip(" .,:،؛-"), ""


def parse_brief(text: str, footer: str = "") -> DesignSpec:
    """«اعمل لي بوستر لمطعمي | افتتاح فرع دمياط» ← مواصفات كاملة."""
    raw = (text or "").strip()
    kind = pick_kind(raw)

    colors = _HEX.findall(raw)
    palette = None
    if len(colors) >= 4:
        palette = (colors[0], colors[1], colors[2], colors[3])
    elif len(colors) == 3:
        palette = (colors[0], colors[1], colors[2], colors[0])
    elif len(colors) == 2:
        palette = (colors[0], colors[1], THEMES[DEFAULT_THEME][2], colors[0])

    body = _HEX.sub(" ", raw)
    kicker = ""
    match = re.search(r"(خصم\s*[\d٠-٩]+\s*[٪%]|[\d٠-٩]+\s*[٪%]\s*خصم)", body)
    if match:
        kicker = localize(re.sub(r"\s+", " ", match.group(1)).strip())
        body = body.replace(match.group(1), " ")
    for filler in _FILLERS:
        body = re.sub(re.escape(filler), " ", body, flags=re.IGNORECASE)

    parts: list[str] = []
    kicker_is_size = False
    size_words = {word.lower() for word in _SIZE_PREFIXES}
    for raw_part in re.split(r"[|\n]", body):
        part = re.sub(r"\s+", " ", raw_part).strip()
        if not part:
            continue
        cleaned, found = _clean_part(part)
        if found and not kicker:
            kicker = found
            low_found = found.lower()
            kicker_is_size = low_found in size_words or any(
                low_found.startswith(word) for word in size_words)
        if cleaned:
            parts.append(cleaned)
    if parts and kicker_is_size:
        kicker = ""

    if not parts and kicker:
        parts = [kicker]
        kicker = ""
    title = localize(parts[0][:120]) if parts else "تصميم"
    subtitle = localize(parts[1][:160]) if len(parts) > 1 else ""
    meta = tuple(localize(p[:80]) for p in parts[2:4])
    return DesignSpec(
        title=title, subtitle=subtitle, meta=meta, kicker=kicker, footer=footer,
        kind=kind, theme=pick_theme(raw, colors), palette=palette,
        template=pick_template(raw, kind),
    )


# ---------------------------------------------------------------- قياس النص

def _char_em(ch: str) -> float:
    if ch.isspace():
        return 0.28
    if "\u0600" <= ch <= "\u06ff":
        return 0.52
    if ch.isdigit():
        return 0.56
    if ch.isupper():
        return 0.64
    return 0.52


def measure(text: str, size: float) -> float:
    """عرض تقديري بوحدات التصميم. مش محتاج خط، فالتخطيط ثابت."""
    return sum(_char_em(ch) for ch in text) * size


def wrap(text: str, size: float, limit: float, max_lines: int = 4) -> list[str]:
    words = (text or "").split()
    if not words:
        return []
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if measure(candidate, size) > limit and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip() + "…"
    return lines


def _fit(text: str, start: float, limit: float, minimum: float,
         max_lines: int = 3) -> tuple[float, list[str]]:
    size = start
    while size > minimum:
        lines = wrap(text, size, limit, 99)
        if len(lines) <= max_lines:
            return size, lines
        size *= 0.92
    return minimum, wrap(text, minimum, limit, max_lines)


def _contrast_ok(bg: str, fg: str) -> bool:
    def lum(hex_color: str) -> float:
        r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
        def lin(c: float) -> float:
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    a, b = lum(bg), lum(fg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05) >= 4.5


def readable_fg(bg: str, fg: str) -> str:
    """لو النص مش مقروء على الخلفية، نختار أقرب أبيض أو أسود مقروء."""
    if _contrast_ok(bg, fg):
        return fg
    return "#FFFFFF" if _contrast_ok(bg, "#FFFFFF") else "#101828"


# ---------------------------------------------------------------- العناصر

def _rect(x, y, w, h, fill, radius=0.0, opacity=1.0) -> dict:
    return {"kind": "rect", "x": x, "y": y, "w": w, "h": h, "fill": fill,
            "radius": radius, "opacity": opacity}


def _circle(cx, cy, r, fill, opacity=1.0) -> dict:
    return {"kind": "circle", "cx": cx, "cy": cy, "r": r, "fill": fill,
            "opacity": opacity}


def _text(x, y, text, size, font="body", fill="#FFFFFF", anchor="start",
          opacity=1.0, rtl=None) -> dict:
    return {"kind": "text", "x": x, "y": y, "text": text, "size": size,
            "font": font, "fill": fill, "anchor": anchor, "opacity": opacity,
            "rtl": has_arabic(text) if rtl is None else rtl}


def _title_lines(spec, x, y, size, limit, anchor="start", font="display",
                 fill="#FFFFFF", line_ratio=1.28, max_lines=3):
    size, lines = _fit(spec.title, size, limit, size * 0.55, max_lines)
    out = []
    for index, line in enumerate(lines):
        out.append(_text(x, y + index * size * line_ratio, line, size, font, fill, anchor))
    return out, y + len(lines) * size * line_ratio


def layout(spec: DesignSpec, width: int, height: int) -> list[dict]:
    """التخطيط الكامل بوحدات التصميم (بكسل). نفس العناصر للـSVG والـPNG."""
    spec = DesignSpec(
        title=localize(spec.title), subtitle=localize(spec.subtitle),
        meta=tuple(localize(line) for line in spec.meta),
        kicker=localize(spec.kicker), footer=localize(spec.footer),
        kind=spec.kind, theme=spec.theme, palette=spec.palette,
        template=spec.template,
    )
    bg, fg, accent, soft = spec.colors
    fg = readable_fg(bg, fg)
    unit = min(width, height)
    W, H = width, height
    elements: list[dict] = [_rect(0, 0, W, H, bg)]
    tall = H / W > 1.5
    boost = 1.28 if tall else 1.0
    pad = unit * 0.085 * (1.15 if tall else 1.0)
    template = spec.template

    if template == "split_band":
        band_h = H * 0.34
        elements.append(_rect(0, H - band_h, W, band_h, soft))
        elements.append(_rect(0, H - band_h, W, unit * 0.012, accent))
        if spec.kicker:
            elements.append(_text(pad, H - band_h - unit * 0.06, spec.kicker,
                                  unit * 0.045, "body_strong", accent))
        block, y = _title_lines(spec, pad, H - band_h + band_h * 0.28,
                                unit * 0.082 * boost, W - pad * 2, "start", "display", fg)
        elements += block
        if spec.subtitle:
            elements.append(_text(pad, y + unit * 0.012, spec.subtitle,
                                  unit * 0.032, "body", fg, "start", 0.85))
        elements.append(_circle(W * 0.86, H * 0.16, unit * 0.11, accent, 0.18))

    elif template == "corner_arc":
        elements.append(_circle(W * 0.92, H * 0.06, unit * 0.34, accent, 0.14))
        elements.append(_circle(W * 0.08, H * 0.96, unit * 0.16, accent, 0.10))
        if spec.kicker:
            elements.append(_text(pad, H * 0.16, spec.kicker, unit * 0.042,
                                  "body_strong", accent))
        block, y = _title_lines(spec, pad, H * 0.40, unit * 0.075 * boost, W * 0.62,
                                "start", "display", fg)
        elements += block
        elements.append(_rect(pad, y + unit * 0.02, unit * 0.10, unit * 0.012, accent))
        if spec.subtitle:
            elements.append(_text(pad, y + unit * 0.10, spec.subtitle,
                                  unit * 0.032, "body", fg, "start", 0.85))
        for index, line in enumerate(spec.meta[:2]):
            elements.append(_text(pad, H * 0.86 + index * unit * 0.045, line,
                                  unit * 0.028, "body_strong", fg, "start", 0.7))

    elif template == "sale_badge":
        elements.append(_rect(0, 0, W, H * 0.30, soft))
        elements.append(_circle(W * 0.5, H * 0.30, unit * 0.20, accent))
        badge = spec.kicker or "عرض"
        elements.append(_text(W * 0.5, H * 0.30, badge, unit * 0.058, "display",
                              bg, "middle"))
        block, y = _title_lines(spec, W * 0.5, H * 0.60, unit * 0.072, W * 0.78,
                                "middle", "display", fg, max_lines=2)
        elements += block
        if spec.subtitle:
            elements.append(_text(W * 0.5, y + unit * 0.02, spec.subtitle,
                                  unit * 0.032, "body", fg, "middle", 0.85))
        elements.append(_rect(W * 0.5 - unit * 0.10, H * 0.88, unit * 0.20,
                              unit * 0.010, accent))

    elif template == "quote_card":
        elements.append(_rect(pad, H * 0.19, unit * 0.055, unit * 0.012, accent, unit * 0.006))
        elements.append(_rect(pad, H * 0.225, unit * 0.085, unit * 0.012, accent, unit * 0.006))
        block, y = _title_lines(spec, pad, H * 0.40, unit * 0.062, W - pad * 2,
                                "start", "quote", fg, 1.35, 4)
        elements += block
        if spec.subtitle:
            elements.append(_text(pad, y + unit * 0.04, spec.subtitle,
                                  unit * 0.030, "body_strong", accent))
        elements.append(_rect(pad, H * 0.88, unit * 0.08, unit * 0.008, accent, 0.5))

    elif template == "event_poster":
        elements.append(_rect(0, 0, W * 0.055, H, accent))
        x = W * 0.055 + pad * 0.9
        if spec.kicker:
            elements.append(_text(x, H * 0.18, spec.kicker, unit * 0.038,
                                  "body_strong", accent))
        block, y = _title_lines(spec, x, H * 0.34, unit * 0.080 * boost, W - x - pad,
                                "start", "display", fg)
        elements += block
        if spec.subtitle:
            elements.append(_text(x, y + unit * 0.02, spec.subtitle, unit * 0.032,
                                  "body", fg, "start", 0.85))
        elements.append(_rect(x, H * 0.76, W - x - pad, unit * 0.004, fg, 0, 0.25))
        for index, line in enumerate(spec.meta[:2]):
            elements.append(_text(x, H * 0.82 + index * unit * 0.045, line,
                                  unit * 0.030, "body_strong", fg, "start", 0.85))

    elif template == "lesson_card":
        elements.append(_rect(0, 0, W, unit * 0.020, accent))
        if spec.kicker:
            elements.append(_text(pad, H * 0.18, spec.kicker, unit * 0.038,
                                  "body_strong", accent))
        block, y = _title_lines(spec, pad, H * 0.34, unit * 0.072, W - pad * 2,
                                "start", "display", fg, max_lines=2)
        elements += block
        if spec.subtitle:
            elements.append(_text(pad, y + unit * 0.02, spec.subtitle, unit * 0.032,
                                  "body", fg, "start", 0.85))
        for index, line in enumerate(spec.meta[:3]):
            cy = H * 0.72 + index * unit * 0.085
            elements.append(_circle(pad + unit * 0.022, cy - unit * 0.010,
                                    unit * 0.022, accent))
            elements.append(_text(pad + unit * 0.022, cy - unit * 0.010,
                                  str(index + 1), unit * 0.024, "body_strong", bg, "middle"))
            elements.append(_text(pad + unit * 0.065, cy - unit * 0.010, line,
                                  unit * 0.030, "body", fg, "start", 0.9))

    else:  # center_bold
        elements.append(_rect(W * 0.5 - unit * 0.06, H * 0.10, unit * 0.12,
                              unit * 0.012, accent))
        if spec.kicker:
            elements.append(_text(W * 0.5, H * 0.17, spec.kicker, unit * 0.042,
                                  "body_strong", accent, "middle"))
        block, y = _title_lines(spec, W * 0.5, H * 0.40, unit * 0.088 * boost, W * 0.84,
                                "middle", "display", fg)
        elements += block
        if spec.subtitle:
            elements.append(_text(W * 0.5, y + unit * 0.02, spec.subtitle,
                                  unit * 0.034, "body", fg, "middle", 0.85))
        elements.append(_rect(W * 0.5 - unit * 0.10, H * 0.88, unit * 0.20,
                              unit * 0.010, accent))

    if spec.footer:
        elements.append(_text(W - pad, H - unit * 0.045, spec.footer,
                              unit * 0.026, "body_strong", fg, "end", 0.55))
    return elements


# ---------------------------------------------------------------- إخراج

def to_svg(elements: list[dict], width: int, height: int) -> str:
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">'
    ]
    for el in elements:
        opacity = f' opacity="{el["opacity"]}"' if el.get("opacity", 1) != 1 else ""
        if el["kind"] == "rect":
            radius = f' rx="{el["radius"]}"' if el.get("radius") else ""
            parts.append(
                f'<rect x="{el["x"]:.1f}" y="{el["y"]:.1f}" width="{el["w"]:.1f}" '
                f'height="{el["h"]:.1f}" fill="{el["fill"]}"{radius}{opacity}/>'
            )
        elif el["kind"] == "circle":
            parts.append(
                f'<circle cx="{el["cx"]:.1f}" cy="{el["cy"]:.1f}" r="{el["r"]:.1f}" '
                f'fill="{el["fill"]}"{opacity}/>'
            )
        else:
            anchor = {"start": "start", "middle": "middle", "end": "end"}[el["anchor"]]
            direction = ' direction="rtl"' if el.get("rtl") else ""
            parts.append(
                f'<text x="{el["x"]:.1f}" y="{el["y"]:.1f}" text-anchor="{anchor}"'
                f'{direction} font-family="Noto Sans Arabic, sans-serif" '
                f'font-size="{el["size"]:.1f}" fill="{el["fill"]}"{opacity}>'
                f'{escape(el["text"])}</text>'
            )
    parts.append("</svg>")
    return "".join(parts)


def render_svg(spec: DesignSpec) -> str:
    width, height = spec.size
    return to_svg(layout(spec, width, height), width, height)


def render_png(spec: DesignSpec, max_width: int = 1080) -> bytes | None:
    """PNG جاهز للنشر. None لو مفيش Pillow أو مفيش خط عربي."""
    try:
        from io import BytesIO

        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    if not fonts_available():
        return None

    width, height = spec.size
    scale = min(1.0, max_width / width)
    out_w, out_h = max(64, int(width * scale)), max(64, int(height * scale))
    img = Image.new("RGB", (out_w, out_h), spec.colors[0])
    draw = ImageDraw.Draw(img)
    cache: dict[tuple[str, int], object] = {}

    def font_for(role: str, size: float):
        key = (role, max(6, int(round(size))))
        if key not in cache:
            path = font_path(role) or font_path("body")
            cache[key] = ImageFont.truetype(path, key[1])
        return cache[key]

    for el in elements_scaled(layout(spec, width, height), scale, out_w, out_h):
        if el["kind"] == "rect":
            x0, y0 = el["x"], el["y"]
            x1, y1 = x0 + el["w"], y0 + el["h"]
            if el.get("radius"):
                draw.rounded_rectangle([x0, y0, x1, y1], radius=el["radius"],
                                       fill=el["fill"])
            else:
                draw.rectangle([x0, y0, x1, y1], fill=el["fill"])
        elif el["kind"] == "circle":
            draw.ellipse([el["cx"] - el["r"], el["cy"] - el["r"],
                          el["cx"] + el["r"], el["cy"] + el["r"]], fill=el["fill"])
        else:
            anchor = {"start": "lm", "middle": "mm", "end": "rm"}[el["anchor"]]
            kwargs = {}
            if el.get("rtl"):
                kwargs = {"direction": "rtl", "language": "ar"}
            draw.text((el["x"], el["y"]), el["text"],
                      font=font_for(el["font"], el["size"]), fill=el["fill"],
                      anchor=anchor, **kwargs)
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def elements_scaled(elements: list[dict], scale: float, width: int, height: int) -> list[dict]:
    """تحويل عناصر التصميم لمقاس الصورة النهائية."""
    out = []
    for el in elements:
        item = dict(el)
        for key in ("x", "y", "w", "h", "cx", "cy", "r", "radius", "size"):
            if key in item:
                item[key] = item[key] * scale
        out.append(item)
    return out


def render(spec: DesignSpec, max_width: int = 1080) -> tuple[bytes, str]:
    """أفضل صيغة متاحة: PNG لو ينفع، وإلا SVG."""
    png = render_png(spec, max_width=max_width)
    if png is not None:
        return png, "image/png"
    return render_svg(spec).encode("utf-8"), "image/svg+xml"


def templates() -> tuple[str, ...]:
    return ("center_bold", "split_band", "corner_arc", "sale_badge",
            "quote_card", "event_poster", "lesson_card")


def describe(spec: DesignSpec) -> dict:
    """اللي هيطلع بالظبط، قبل أي رسم."""
    width, height = spec.size
    return {
        "template": spec.template,
        "size": [width, height],
        "size_label": SIZE_LABELS.get(spec.kind, spec.kind),
        "theme": spec.theme,
        "colors": list(spec.colors),
        "title": spec.title,
        "subtitle": spec.subtitle,
        "meta": list(spec.meta),
        "kicker": spec.kicker,
        "provider": "local",
    }


def request_preview(text: str, footer: str = "كيميت") -> dict:
    spec = parse_brief(text, footer=footer)
    info = describe(spec)
    png = render_png(spec, max_width=600)
    info["format"] = "png" if png else "svg"
    return info
