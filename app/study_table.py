"""The daily study table, drawn as a PNG.

Free and local: Pillow draws it, and the Arabic is shaped by Pillow's own
Raqm support (the Pillow wheels ship libraqm). No paid service, no browser.
If Pillow was built without Raqm, arabic_reshaper + python-bidi are used
when they are installed, and otherwise the letters are drawn unjoined.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from pathlib import Path
from typing import Any

WIDTH = 1080
MARGIN = 56
BREAK_MINUTES = 5

WEEKDAYS = {
    0: "الاثنين",
    1: "الثلاثاء",
    2: "الأربعاء",
    3: "الخميس",
    4: "الجمعة",
    5: "السبت",
    6: "الأحد",
}
MONTHS = {
    1: "يناير",
    2: "فبراير",
    3: "مارس",
    4: "أبريل",
    5: "مايو",
    6: "يونيو",
    7: "يوليو",
    8: "أغسطس",
    9: "سبتمبر",
    10: "أكتوبر",
    11: "نوفمبر",
    12: "ديسمبر",
}

DEFAULT_VERSE = "وَقُل رَّبِّ زِدْنِي عِلْمًا"
DEFAULT_LINE = "إنت قادر. مذاكرة شوية كل يوم بتفرق في الآخر."

BUNDLED_FONTS = Path(__file__).resolve().parent / "assets" / "fonts"

# The bundled font comes first, so the image looks the same on every
# machine. System fonts are only a fallback if the files were removed.
FONT_CANDIDATES = (
    str(BUNDLED_FONTS / "NotoSansArabic-SemiBold.ttf"),
    str(BUNDLED_FONTS / "NotoSansArabic-Regular.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSansArabic-SemiBold.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "/System/Library/Fonts/GeezaPro.ttc",
)

BG = (18, 26, 40)
CARD = (26, 37, 56)
LINE = (44, 62, 88)
TEXT = (236, 240, 246)
MUTED = (160, 178, 200)
ACCENT = (232, 190, 92)
STUDY = (126, 217, 180)
SOLVE = (140, 178, 235)


class StudyTableError(ValueError):
    """The plan cannot be drawn."""


@dataclass
class Row:
    subject: str
    study_minutes: int = 45
    solve_minutes: int = 30


@dataclass
class Plan:
    day: date
    rows: list[Row] = field(default_factory=list)
    start: time = time(16, 0)
    verse: str = DEFAULT_VERSE
    encouragement: str = DEFAULT_LINE


def _clock(delta: timedelta) -> str:
    total = int(delta.total_seconds()) // 60
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def build_schedule(plan: Plan) -> list[dict[str, Any]]:
    """Start and end for each row, with a 5-minute break in between."""
    if not plan.rows:
        raise StudyTableError("The plan has no subjects.")

    moment = timedelta(hours=plan.start.hour, minutes=plan.start.minute)
    schedule = []

    for index, row in enumerate(plan.rows):
        study_start = moment
        study_end = study_start + timedelta(minutes=row.study_minutes)
        solve_start = study_end + timedelta(minutes=BREAK_MINUTES)
        solve_end = solve_start + timedelta(minutes=row.solve_minutes)
        schedule.append(
            {
                "subject": row.subject,
                "study_minutes": row.study_minutes,
                "solve_minutes": row.solve_minutes,
                "break_minutes": BREAK_MINUTES,
                "start": _clock(study_start),
                "study_end": _clock(study_end),
                "solve_start": _clock(solve_start),
                "end": _clock(solve_end),
                "last": index == len(plan.rows) - 1,
            }
        )
        moment = solve_end + timedelta(minutes=BREAK_MINUTES)

    return schedule


def _font_path() -> str | None:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return None


def _shape(text: str, *, raqm: bool) -> str:
    """Pillow with Raqm shapes Arabic itself; otherwise reshape by hand."""
    if raqm:
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


def render(plan: Plan) -> bytes:
    from PIL import Image, ImageDraw, ImageFont, features

    font_path = _font_path()
    if font_path is None:
        raise StudyTableError("No Arabic font was found on this machine.")

    raqm = bool(features.check("raqm"))
    direction = "rtl" if raqm else None

    def font(size: int):
        return ImageFont.truetype(font_path, size)

    title_font, date_font = font(64), font(38)
    head_font, cell_font = font(34), font(36)
    small_font, verse_font = font(30), font(40)
    line_font = font(32)

    schedule = build_schedule(plan)
    row_height = 108
    break_height = 76
    # Height is worked out from the rows so the verse box is never cut off.
    table_top = MARGIN + 190
    table_height = (
        len(schedule) * row_height + (len(schedule) - 1) * break_height
    )
    sticker_y = table_top + 90 + table_height + 40
    verse_y = sticker_y + 200
    height = verse_y + 130 + MARGIN
    image = Image.new("RGB", (WIDTH, height), BG)
    draw = ImageDraw.Draw(image)

    def write(x, y, text, used_font, fill=TEXT, anchor="ra"):
        draw.text(
            (x, y),
            _shape(text, raqm=raqm),
            font=used_font,
            fill=fill,
            anchor=anchor,
            direction=direction,
        )

    right = WIDTH - MARGIN
    write(right, MARGIN, "جدول مذاكرة النهاردة", title_font, TEXT)
    write(
        right,
        MARGIN + 86,
        f"{WEEKDAYS[plan.day.weekday()]} {plan.day.day} {MONTHS[plan.day.month]}"
        f" {plan.day.year}",
        date_font,
        ACCENT,
    )

    top = MARGIN + 190
    draw.rounded_rectangle(
        (MARGIN, top, WIDTH - MARGIN, top + 76),
        radius=18,
        fill=CARD,
        outline=LINE,
    )
    for label, x in (
        ("المادة", right - 20),
        ("دراسة", right - 430),
        ("حل", right - 600),
        ("من", right - 740),
        ("إلى", right - 860),
    ):
        write(x, top + 18, label, head_font, MUTED)

    y = top + 90
    for item in schedule:
        draw.rounded_rectangle(
            (MARGIN, y, WIDTH - MARGIN, y + row_height - 12),
            radius=18,
            fill=CARD,
            outline=LINE,
        )
        write(right - 20, y + 22, item["subject"], cell_font, TEXT)
        write(right - 430, y + 22, f"{item['study_minutes']}د", cell_font, STUDY)
        write(right - 600, y + 22, f"{item['solve_minutes']}د", cell_font, SOLVE)
        write(right - 740, y + 22, item["start"], cell_font, MUTED)
        write(right - 860, y + 22, item["end"], cell_font, MUTED)

        y += row_height
        if not item["last"]:
            write(
                right - 34,
                y + 16,
                f"بريك {item['break_minutes']} دقايق",
                small_font,
                MUTED,
            )
            y += break_height

    # A small cartoon sticker: a smiling face holding a pencil.
    face_x = WIDTH - MARGIN - 90
    draw.ellipse(
        (face_x - 70, sticker_y, face_x + 70, sticker_y + 140),
        fill=(255, 214, 102),
        outline=(120, 84, 20),
        width=4,
    )
    draw.ellipse(
        (face_x - 34, sticker_y + 44, face_x - 14, sticker_y + 64),
        fill=(40, 30, 10),
    )
    draw.ellipse(
        (face_x + 14, sticker_y + 44, face_x + 34, sticker_y + 64),
        fill=(40, 30, 10),
    )
    draw.arc(
        (face_x - 34, sticker_y + 66, face_x + 34, sticker_y + 116),
        10,
        170,
        fill=(40, 30, 10),
        width=6,
    )
    draw.polygon(
        [
            (face_x + 60, sticker_y + 118),
            (face_x + 96, sticker_y + 100),
            (face_x + 86, sticker_y + 134),
        ],
        fill=(232, 190, 92),
        outline=(120, 84, 20),
    )

    write(
        WIDTH - MARGIN - 210,
        sticker_y + 20,
        plan.encouragement,
        line_font,
        TEXT,
    )

    draw.rounded_rectangle(
        (MARGIN, verse_y, WIDTH - MARGIN, verse_y + 130),
        radius=22,
        fill=(30, 46, 40),
        outline=(52, 96, 78),
    )
    write(
        WIDTH / 2,
        verse_y + 65,
        plan.verse,
        verse_font,
        (186, 232, 206),
        anchor="mm",
    )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def plan_from_payload(payload: dict[str, Any]) -> Plan:
    """Build a Plan from the JSON the API receives."""
    raw_day = payload.get("day")
    day = date.fromisoformat(str(raw_day)) if raw_day else date.today()

    raw_start = str(payload.get("start_time") or "16:00")
    try:
        hour, minute = (int(part) for part in raw_start.split(":")[:2])
        start = time(hour, minute)
    except ValueError as exc:
        raise StudyTableError("start_time must look like 16:00.") from exc

    rows = []
    for item in payload.get("rows") or []:
        subject = str(item.get("subject") or "").strip()
        if not subject:
            continue
        rows.append(
            Row(
                subject=subject[:40],
                study_minutes=int(item.get("study_minutes") or 45),
                solve_minutes=int(item.get("solve_minutes") or 30),
            )
        )

    return Plan(
        day=day,
        rows=rows,
        start=start,
        verse=str(payload.get("verse") or DEFAULT_VERSE)[:120],
        encouragement=str(payload.get("encouragement") or DEFAULT_LINE)[:120],
    )
