"""صور لتصميم الواجهة الجديد: قايمة محادثات زي شات جي بي تي/بيربليكسيتي/جيميناي.

بيولّد تلات صور: القايمة الكاملة، محادثة مفتوحة، والموبايل بالـdrawer مفتوح.
بيستخدم نفس ألوان المظاهر ونفس الخطوط بتاعت `theme_preview.py`.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw  # noqa: E402

from kemet_ext import appearance  # noqa: E402
from tools.theme_preview import _font, _mix, _text  # noqa: E402

CONVERSATIONS = [
    ("المحادثة المشتركة", [("المحادثة المشتركة، تيليجرام وواتساب والتطبيق",
                            "آخر رسالة: نكمل من عند باب المرفوعات", "١١:٠٥", False)]),
    ("النهاردة", [("إعراب الفاعل في سورة البقرة", "الفاعل مرفوع وعلامة رفعه الضمة", "١٠:٤٢", True),
                  ("خطة مراجعة النحو قبل الامتحان", "قسّمتها على ٤ أيام، أثقل يوم السبت", "٠٩:١٥", False)]),
    ("أمس", [("تسميع متن الآجرومية", "وقفت عند باب المرفوعات، نكمل بكرة", "٢٢:٠٧", False),
             ("شرح الفرق بين الحال والتمييز", "الحال بيبين هيئة، والتمييز بيبين نوع", "١٨:٣٠", False)]),
    ("آخر ٧ أيام", [("مراجعة الفقه: باب الطهارة", "الأسئلة اللي غلطت فيها اتجمعت في دفتر الأخطاء", "الأحد", False),
                    ("تلخيص قواعد الإعراب", "٢٤ قاعدة في صفحة واحدة", "السبت", False)]),
    ("أقدم", [("أول محادثة عن خطة الثانوية", "اتفقنا على ٣ ساعات مذاكرة يوميًا", "٣ ديسمبر", False)]),
]


def draw_sidebar(draw, box, *, rtl, lang, colors, copy, width, mobile=False):
    bg, fg, accent, surface = colors
    line = _mix(bg, fg, 0.18)
    muted = _mix(bg, fg, 0.62)
    sidebar = _mix(surface, bg, 0.45)
    anchor = "right" if rtl else "left"
    x_in = box[2] - 34 if rtl else box[0] + 34
    x_out = box[0] + 22 if rtl else box[2] - 22

    draw.rounded_rectangle(box, radius=20, fill=sidebar)
    head_f = _font("body_strong", 19, lang)
    small_f = _font("body", 15, lang)
    tiny_f = _font("body", 13, lang)

    _text(draw, (x_in, box[1] + (46 if mobile else 18)), copy["brand"],
          _font("display", 24, lang), accent, align=anchor, lang=lang)

    # زر محادثة جديدة
    btn_top = box[1] + (92 if mobile else 58)
    btn = [box[0] + 14, btn_top, box[2] - 14, btn_top + 44]
    draw.rounded_rectangle(btn, radius=14, fill=accent)
    _text(draw, ((btn[0] + btn[2]) // 2, btn_top + 11), copy["new_chat"],
          head_f, bg, align="center", lang=lang)

    # مربع البحث
    sea_top = btn_top + 56
    search = [box[0] + 14, sea_top, box[2] - 14, sea_top + 38]
    draw.rounded_rectangle(search, radius=12, outline=line, width=2)
    _text(draw, (x_in - 4, sea_top + 8), copy["search"], small_f, muted,
          align=anchor, lang=lang)

    top = sea_top + 58
    for group, items in CONVERSATIONS:
        _text(draw, (x_in, top), group, tiny_f, muted, align=anchor, lang=lang)
        top += 26
        for title, preview, when, active in items:
            row = [box[0] + 10, top, box[2] - 10, top + 56]
            if active:
                draw.rounded_rectangle(row, radius=12, fill=_mix(sidebar, accent, 0.22))
            _text(draw, (x_in - 8, top + 6), title, small_f,
                  fg if active else _mix(bg, fg, 0.85), align=anchor, lang=lang)
            _text(draw, (x_in - 8, top + 30), preview, tiny_f, muted, align=anchor, lang=lang)
            _text(draw, (x_out + 8, top + 30), when, tiny_f, muted,
                  align="left" if rtl else "right", lang=lang)
            top += 62
        top += 8
    return sidebar


def draw_window(out_path: str, *, palette="nile", mode="light", lang="ar",
                w=1180, h=760, mobile=False) -> str:
    copy = dict(TEXTS[lang])
    rtl = copy["dir"] == "rtl"
    bg, fg, accent, surface = appearance.colors(palette, mode)
    line = _mix(bg, fg, 0.18)
    muted = _mix(bg, fg, 0.62)
    bubble_in = _mix(surface, fg, 0.06)
    bubble_out = _mix(accent, bg, 0.18 if mode == "dark" else 0.12)

    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([6, 6, w - 6, h - 6], radius=24, outline=line, width=2)

    side_w = 300 if not mobile else int(w * 0.78)
    if rtl:
        box = [w - side_w - 6, 6, w - 6, h - 6]
        main = [16, 16, w - side_w - 16, h - 16]
    else:
        box = [6, 6, side_w + 6, h - 6]
        main = [side_w + 16, 16, w - 16, h - 16]
    if mobile:
        # على الموبايل الشريط بيتغطى على المحتوى (drawer) — فبيترسم بعده
        box = [0, 0, side_w, h] if rtl else [w - side_w, 0, w, h]
        main = [10, 10, w - 10, h - 10]

    if not mobile:
        draw_sidebar(draw, box, rtl=rtl, lang=lang, colors=(bg, fg, accent, surface),
                     copy=copy, width=w)

    anchor = "right" if rtl else "left"
    head_f = _font("body_strong", 21, lang)
    body_f = _font("body", 20, lang)
    small_f = _font("body", 15, lang)
    x_in = main[2] - 24 if rtl else main[0] + 24

    _text(draw, (x_in, main[1] + 8), copy["title"], head_f, fg, align=anchor, lang=lang)
    _text(draw, (x_in, main[1] + 40), copy["sub"], small_f, muted, align=anchor, lang=lang)

    y = main[1] + 96
    for who, text in (("user", copy["ask"]), ("kemet", copy["answer"]),
                      ("user", copy["ask2"]), ("kemet", copy["answer2"])):
        bubble = bubble_out if who == "user" else bubble_in
        bw = min(560, main[2] - main[0] - 60)
        if who == "user":
            x0 = main[2] - bw if rtl else main[0]
        else:
            x0 = main[0] if rtl else main[2] - bw
        draw.rounded_rectangle([x0, y, x0 + bw, y + 74], radius=16, fill=bubble)
        if who == "kemet":
            edge = x0 + bw - 5 if rtl else x0
            draw.rounded_rectangle([edge, y + 10, edge + 5, y + 64], radius=3, fill=accent)
        tx = x0 + bw - 18 if rtl else x0 + 18
        _text(draw, (tx, y + 14), text, body_f, fg, align=anchor, lang=lang)
        _text(draw, (tx, y + 44), copy["time"], small_f, muted, align=anchor, lang=lang)
        y += 92

    box_top = h - 92
    draw.rounded_rectangle([main[0] + 20, box_top, main[2] - 20, box_top + 64],
                           radius=18, outline=line, width=2)
    _text(draw, (main[2] - 44 if rtl else main[0] + 44, box_top + 18), copy["placeholder"],
          body_f, muted, align=anchor, lang=lang)
    send_x = main[0] + 54 if rtl else main[2] - 54
    draw.ellipse([send_x - 24, box_top + 10, send_x + 24, box_top + 58], fill=accent)
    # سهم الإرسال: بيتجه ناحية اتجاه الكتابة
    tip = send_x - 11 * (1 if rtl else -1)
    draw.line([tip, box_top + 34, send_x + 11 * (1 if rtl else -1), box_top + 24],
              fill=bg, width=4)
    draw.line([tip, box_top + 34, send_x + 11 * (1 if rtl else -1), box_top + 44],
              fill=bg, width=4)
    draw.line([send_x + 4 * (1 if rtl else -1), box_top + 34,
               send_x + 11 * (1 if rtl else -1), box_top + 34], fill=bg, width=4)

    if mobile:
        # طبقة تعتيم خفيفة على الباقي، وبعدها الشريط فوق الكل
        rest = [side_w, 0, w, h] if rtl else [0, 0, w - side_w, h]
        draw.rectangle(rest, fill=_mix(bg, "#000000", 0.35))
        draw_sidebar(draw, box, rtl=rtl, lang=lang, colors=(bg, fg, accent, surface),
                     copy=copy, width=w, mobile=True)
        _text(draw, ((box[2] - 34) if rtl else (box[0] + 34), 14), copy["close"],
              _font("body", 15, lang), muted,
              align="right" if rtl else "left", lang=lang)

    img.save(out_path)
    return out_path


TEXTS = {
    "ar": {"dir": "rtl", "brand": "كيميت", "new_chat": "محادثة جديدة",
           "search": "ابحث في المحادثات", "title": "إعراب الفاعل",
           "sub": "محادثة النهاردة، الساعة ١٠:٤٢", "ask": "إيه إعراب الفاعل في «جاء الطالب»؟",
           "answer": "الفاعل «الطالب» مرفوع وعلامة رفعه الضمة الظاهرة.",
           "ask2": "ولو كان مثنى؟", "answer2": "يبقى مرفوع بالألف: «جاء الطالبان».",
           "time": "١٠:٤٢", "placeholder": "اكتب سؤالك هنا", "close": "إغلاق"},
    "en": {"dir": "ltr", "brand": "KEMET", "new_chat": "New chat",
           "search": "Search chats", "title": "The subject case",
           "sub": "Today, 10:42", "ask": "What case is the subject in \"came the student\"?",
           "answer": "The subject is in the nominative, marked by damma.",
           "ask2": "And in the dual?", "answer2": "Nominative with alif: \"the two students\".",
           "time": "10:42", "placeholder": "Type your question", "close": "Close"},
}


def main() -> int:
    out = Path("/downloads/kemet-chat-layout")
    out.mkdir(parents=True, exist_ok=True)
    made = [
        draw_window(str(out / "01-sidebar-ar.png"), palette="nile", mode="light"),
        draw_window(str(out / "02-conversation-ar.png"), palette="cleopatra", mode="dark"),
        draw_window(str(out / "03-mobile-drawer-ar.png"), palette="papyrus", mode="light",
                    w=430, h=860, mobile=True),
    ]
    for path in made:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
