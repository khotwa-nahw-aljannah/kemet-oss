"""ثيمات كيميت التلاتة (بند: «ثيمات المنصة تعملي زيها في كيميت»).

التلاتة ألوانها مأخوذة من ثيمات المنصة اللي اتعملت قبل كده في `kemet-themes/`:
  • كليوباترا — أسود عميق وذهب (#0b0b0f / #c1a033) من `cleopatra-dark`.
  • منصتي   — ورق بردي دافي ونحاسي (#fbf3e4 / #bb722f) من `papyrus-light`.
  • شات     — لازوردي على كحلي عميق (#0a1030 / #3654cb) من `lapis-dark`.

الثيم بيتغيّر من النافذة نفسها، والاختيار بيتحفظ في `~/Kemet/settings.json`، وبيتطبّق
على كل عناصر الواجهة (خلفية، نصوص، أزرار، قوائم، حقول، حدود) من مكان واحد.
"""
from __future__ import annotations

import json
import os

THEMES = {
    "كليوباترا": {
        "bg": "#0b0b0f", "panel": "#14141b", "panel_alt": "#1b1b24",
        "text": "#f2ecd9", "muted": "#a9a290", "accent": "#c1a033",
        "accent_text": "#161306", "border": "#2a2a35", "danger": "#b91c1c",
    },
    "منصتي": {
        "bg": "#fbf3e4", "panel": "#fffaf0", "panel_alt": "#f4e6d1",
        "text": "#3a2a18", "muted": "#8a6f52", "accent": "#bb722f",
        "accent_text": "#fffaf0", "border": "#e8ccae", "danger": "#a8321f",
    },
    "شات": {
        "bg": "#0a1030", "panel": "#111a3f", "panel_alt": "#17255f",
        "text": "#eaf0ff", "muted": "#93a2cf", "accent": "#3654cb",
        "accent_text": "#ffffff", "border": "#1f2c63", "danger": "#e0483f",
    },
}

DEFAULT = "كليوباترا"


def theme_names() -> list:
    return list(THEMES)


def load_theme() -> str:
    return load_choice()


def save_theme(name: str) -> dict:
    return save_choice(name)


def apply_theme(widget, name: str) -> dict:
    return apply(widget, name)


def available() -> list:
    return list(THEMES)


def palette(name: str) -> dict:
    return dict(THEMES.get(name, THEMES[DEFAULT]))


def settings_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Kemet", "settings.json")


def load_choice() -> str:
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            name = str(json.load(fh).get("theme") or "")
    except (OSError, ValueError, TypeError):
        return DEFAULT
    return name if name in THEMES else DEFAULT


def save_choice(name: str) -> dict:
    if name not in THEMES:
        return {"ok": False, "verdict": "ثيم غير معروف"}
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
            if not isinstance(data, dict):
                data = {}
    except (OSError, ValueError):
        data = {}
    data["theme"] = name
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    return {"ok": True, "theme": name, "path": path, "verdict": f"الثيم اتحفظ: {name}"}


def stylesheet(name: str) -> str:
    p = palette(name)
    return f"""
    QMainWindow, QWidget {{ background: {p['bg']}; color: {p['text']}; }}
    QGroupBox {{
        border: 1px solid {p['border']}; border-radius: 10px;
        margin-top: 14px; padding: 8px; background: {p['panel']};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin; left: 12px; padding: 0 6px;
        color: {p['accent']};
    }}
    QListWidget, QLineEdit, QComboBox, QTextEdit, QAbstractItemView {{
        background: {p['panel_alt']}; color: {p['text']};
        border: 1px solid {p['border']}; border-radius: 8px; padding: 6px;
        selection-background-color: {p['accent']};
        selection-color: {p['accent_text']};
    }}
    QListWidget::item {{ color: {p['text']}; background: transparent; padding: 2px; }}
    QListWidget::item:selected {{ background: {p['accent']}; color: {p['accent_text']}; }}
    QComboBox QAbstractItemView {{ background: {p['panel_alt']}; color: {p['text']}; }}
    QPushButton {{
        background: {p['panel_alt']}; color: {p['text']};
        border: 1px solid {p['border']}; border-radius: 8px; padding: 6px 12px;
    }}
    QPushButton:hover {{ border-color: {p['accent']}; }}
    QPushButton#primary {{ background: {p['accent']}; color: {p['accent_text']}; border: none; }}
    QPushButton#stop {{ background: {p['danger']}; color: #ffffff; border: none; padding: 8px; }}
    QLabel {{ color: {p['muted']}; }}
    QStatusBar {{ background: {p['panel']}; color: {p['muted']}; }}
    QSplitter::handle {{ background: {p['border']}; }}
    """


def apply(widget, name: str) -> dict:
    """تطبيق الثيم على النافذة كلها من مكان واحد."""
    if name not in THEMES:
        return {"ok": False, "verdict": "ثيم غير معروف", "available": available()}
    widget.setStyleSheet(stylesheet(name))
    return {"ok": True, "theme": name, "verdict": f"الثيم اتطبّق: {name}"}
