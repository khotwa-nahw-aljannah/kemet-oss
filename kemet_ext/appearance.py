"""الألوان والمظاهر: باليتات على هوية كليوباترا، كل واحدة فاتح وغامق.

القديم في `design.THEMES` زي ما هو — إحنا بنضيف مش بنستبدل. المفتاح بيبقى
`<palette>-<mode>` (مثال: `nile-dark`)، و`install()` بتسجله في `design` عشان
`DesignSpec(theme=...)` تشتغل بيه من غير أي تغيير في باقي الكود.
"""
from __future__ import annotations

from dataclasses import dataclass

MODES = ("light", "dark")


@dataclass(frozen=True)
class Palette:
    key: str
    label_ar: str
    label_en: str
    accent: str
    dark_bg: str
    dark_surface: str
    light_bg: str
    light_surface: str
    dark_fg: str = "#F7F5EF"
    light_fg: str = "#161616"


# هوية كليوباترا: ذهب على أوبسيديان، نيل، بردية، لازورد، ورخام.
PALETTES: dict[str, Palette] = {
    # الاسم مميز عن «كليوباترا الملكي» و«كليوباترا الشمسي»: تلات باليتات
    # مختلفة مش لازم يتلخبطوا في القايمة.
    "cleopatra": Palette("cleopatra", "الفرعوني", "Pharaonic", "#D4AF37",
                         "#0B0B0F", "#1A1712", "#FBF7EE", "#F1E7D2"),
    "nile": Palette("nile", "النيل", "Nile", "#2A9D8F",
                    "#07211F", "#0F3B36", "#F2FAF8", "#DCEEE9"),
    "papyrus": Palette("papyrus", "البردية", "Papyrus", "#B5651D",
                       "#20180F", "#332617", "#FBF3E4", "#F0E1C8"),
    "lapis": Palette("lapis", "اللازورد", "Lapis", "#3B5BDB",
                     "#0A1030", "#141C46", "#F4F6FF", "#E2E7FB"),
    "alabaster": Palette("alabaster", "الرخام", "Alabaster", "#9C6B2F",
                         "#15140F", "#24221A", "#FDFCF8", "#EFECE2"),
    # نسختين من هوية كليوباترا يختار من بينهم: ملكي (ذهب على أوبسيديان مايل
    # للازورد، أهدى وأفخم) وشمسي (ذهب نحاسي على بردية دافئة، أقرب للنور).
    "cleopatra_royal": Palette("cleopatra_royal", "كليوباترا الملكي",
                               "Cleopatra Royal", "#E3C05A",
                               "#0A0B14", "#161A2B", "#FCF8EF", "#EFE5CF"),
    "cleopatra_sun": Palette("cleopatra_sun", "كليوباترا الشمسي",
                             "Cleopatra Sun", "#B4762A",
                             "#171008", "#2A1D10", "#FDF7E9", "#F3E4C6"),
}

# قرار صاحب الحساب: الافتراضي «كليوباترا الملكي»، وكل الباليتات متاحة للتبديل.
DEFAULT_PALETTE = "cleopatra_royal"
DEFAULT_MODE = "dark"


def theme_key(palette: str, mode: str) -> str:
    if palette not in PALETTES:
        raise ValueError(f"باليت مش معروف: {palette}")
    if mode not in MODES:
        raise ValueError(f"وضع مش معروف: {mode}")
    return f"{palette}-{mode}"


def colors(palette: str, mode: str) -> tuple[str, str, str, str]:
    """(خلفية، نص، لون مميز، سطح) — نفس ترتيب `design.THEMES`."""
    item = PALETTES[theme_key(palette, mode).rsplit("-", 1)[0]]
    if mode == "dark":
        return (item.dark_bg, item.dark_fg, item.accent, item.dark_surface)
    return (item.light_bg, item.light_fg, item.accent, item.light_surface)


def themes() -> dict[str, tuple[str, str, str, str]]:
    return {theme_key(p.key, mode): colors(p.key, mode)
            for p in PALETTES.values() for mode in MODES}


def labels() -> dict[str, str]:
    out: dict[str, str] = {}
    for palette in PALETTES.values():
        for mode in MODES:
            suffix = "فاتح" if mode == "light" else "غامق"
            out[theme_key(palette.key, mode)] = f"{palette.label_ar} — {suffix}"
    return out


def install() -> dict[str, tuple[str, str, str, str]]:
    """تسجيل الباليتات في `design` من غير ما نلمس الـ٧ اللي موجودين."""
    from . import design

    added = themes()
    for key, value in added.items():
        design.THEMES.setdefault(key, value)
    for key, value in labels().items():
        design.THEME_LABELS.setdefault(key, value)
    return added


def catalogue() -> list[dict[str, str]]:
    return [{"key": p.key, "label_ar": p.label_ar, "label_en": p.label_en,
             "accent": p.accent} for p in PALETTES.values()]


def is_known_theme(key: str) -> bool:
    try:
        theme_key(*str(key).rsplit("-", 1))
    except (ValueError, TypeError):
        return False
    return True
