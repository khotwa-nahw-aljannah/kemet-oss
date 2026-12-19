"""معاينة المظاهر: نافذة محادثة كاملة بلون كل مظهر (صورة للعرض بس).

بيستخدم نفس خطوط كيميت العربية، وكل النص عربي — لأن خط كوفيّ العربي
مفيهوش حروف لاتينية، والنص اللاتيني كان بيطلع مربعات فاضية.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from kemet_ext import appearance, design  # noqa: E402

JP_FONT = "/tmp/NotoSansCJKjp-Regular.otf"     # خط ياباني للعرض بس (OFL)

TEXTS = {
    "ar": {
        "dir": "rtl", "lang": "ar", "brand": "كيميت", "sub": "مساعد المذاكرة",
        "nav": ("المحادثة", "المهام", "المظهر", "الإعدادات"), "title": "المحادثة",
        "user": "ذاكرلي النحو النهاردة، ومعايا ساعة بس",
        "reply": "تمام يا أحمد. نبدأ بالفاعل والمفعول، وبعدها ٣ أسئلة قصيرة",
        "second": "جاهز؟ أول سؤال: إيه الفاعل في «كتب الطالب الدرس»؟",
        "placeholder": "اكتب سؤالك هنا", "footer": "كيميت بيقول لما مش متأكد، مش بيخمّن",
        "time": "أحمد، ٩:٤١ م", "theme_label": "كليوباترا",
    },
    "en": {
        "dir": "ltr", "lang": "en", "brand": "KEMET", "sub": "Study assistant",
        "nav": ("Chat", "Tasks", "Appearance", "Settings"), "title": "Chat",
        "user": "Help me study Arabic grammar today, I have one hour",
        "reply": "Sure, Ahmed. We start with the subject and object, then three short questions",
        "second": "Ready? First question: what is the subject in \"the student wrote the lesson\"?",
        "placeholder": "Type your question here", "footer": "KEMET says when it isn't sure, it doesn't guess",
        "time": "Ahmed, 9:41 PM", "theme_label": "Cleopatra",
    },
    "ja": {
        "dir": "ltr", "lang": "ja", "brand": "ケメット", "sub": "学習アシスタント",
        "nav": ("チャット", "タスク", "外観", "設定"), "title": "チャット",
        "user": "今日は文法を1時間だけ勉強したいです",
        "reply": "了解です、アハメドさん。まず主語と目的語から始めて、そのあと短い質問を3つします",
        "second": "準備はいいですか？最初の質問：この文の主語はどれですか？",
        "placeholder": "ここに質問を書いてください", "footer": "ケメットは自信がないときは推測しません",
        "time": "アハメド、午後9:41", "theme_label": "クレオパトラ",
    },
}


def _font(role: str, size: int, lang: str = "ar"):
    if lang == "ja":
        return ImageFont.truetype(JP_FONT, size)
    if lang == "en":
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    path = design.font_path(role) or design.font_path("body")
    if not path:
        raise SystemExit("مفيش خط عربي متاح")
    return ImageFont.truetype(path, size)


def _fit(draw, text, lang, max_width, *, start=24, pad=80, role="body"):
    """أكبر حجم خط يخلّي النص داخل الصندوق — مش بنسيب النص يطلع بره."""
    size = start
    while size > 12:
        font = _font(role, size, lang)
        if draw.textlength(text, font=font) + pad <= max_width:
            return font, int(draw.textlength(text, font=font)) + pad
        size -= 1
    font = _font(role, 12, lang)
    return font, max_width


def _text(draw, xy, text, font, fill, *, align="right", lang="ar"):
    if lang == "ar":
        draw.text(xy, text, font=font, fill=fill, direction="rtl", language="ar",
                  anchor={"right": "ra", "left": "la", "center": "ma"}[align])
        return
    draw.text(xy, text, font=font, fill=fill,
              anchor={"right": "ra", "left": "la", "center": "ma"}[align])


def _mix(a: str, b: str, ratio: float) -> str:
    def parts(value):
        value = value.lstrip("#")
        return [int(value[i:i + 2], 16) for i in (0, 2, 4)]

    left, right = parts(a), parts(b)
    return "#" + "".join(f"{round(x + (y - x) * ratio):02x}" for x, y in zip(left, right))


def draw_window(palette: str, mode: str, out_path: str, *, lang: str = "ar",
                w: int = 1000, h: int = 700) -> str:
    copy = dict(TEXTS.get(lang, TEXTS["ar"]))
    palette_labels = {"ar": appearance.PALETTES[palette].label_ar,
                      "en": appearance.PALETTES[palette].label_en,
                      "ja": {"cleopatra": "クレオパトラ", "nile": "ナイル",
                             "papyrus": "パピルス", "lapis": "ラピス",
                             "alabaster": "アラバスター"}.get(
                                 palette, appearance.PALETTES[palette].label_en)}
    copy["theme_label"] = palette_labels.get(lang, appearance.PALETTES[palette].label_en)
    rtl = copy["dir"] == "rtl"
    bg, fg, accent, surface = appearance.colors(palette, mode)
    line = _mix(bg, fg, 0.18)
    muted = _mix(bg, fg, 0.62)
    bubble_in = _mix(surface, fg, 0.06)
    bubble_out = _mix(accent, bg, 0.18 if mode == "dark" else 0.12)
    sidebar = _mix(surface, bg, 0.45)

    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)

    title_f = _font("display", 34, lang)
    head_f = _font("body_strong", 22, lang)
    body_f = _font("body", 24, lang)
    small_f = _font("body", 18, lang)

    draw.rounded_rectangle([8, 8, w - 8, h - 8], radius=22, outline=line, width=2)
    draw.rounded_rectangle([8, 8, w - 8, 74], radius=22, fill=sidebar)
    draw.rectangle([8, 56, w - 8, 74], fill=sidebar)

    # الشريط الجانبي: يمين في العربي، شمال في الإنجليزي والياباني
    side_w = 236
    if rtl:
        panel = [w - side_w - 8, 8, w - 8, h - 8]
        edge_x = w - side_w - 6
        text_x = w - 34
        nav_x = w - 44
        divider = [w - side_w - 6, 76, w - side_w - 6, h - 20]
    else:
        panel = [8, 8, side_w + 8, h - 8]
        edge_x = side_w + 6
        text_x = 34
        nav_x = 44
        divider = [side_w + 6, 76, side_w + 6, h - 20]
    draw.rounded_rectangle(panel, radius=22, fill=sidebar)
    draw.rectangle([panel[0], 8, panel[0] + 20 if not rtl else panel[2] - 20, h - 8],
                   fill=sidebar)

    anchor = "right" if rtl else "left"
    _text(draw, (text_x, 26), copy["brand"], title_f, accent, align=anchor, lang=lang)
    _text(draw, (text_x, 72), copy["sub"], small_f, muted, align=anchor, lang=lang)
    for index, item in enumerate(copy["nav"]):
        top = 140 + index * 54
        if index == 0:
            box = ([w - side_w, top - 12, w - 24, top + 34] if rtl
                   else [24, top - 12, side_w, top + 34])
            draw.rounded_rectangle(box, radius=14, fill=_mix(sidebar, accent, 0.22))
        _text(draw, (nav_x, top), item, head_f,
              fg if index == 0 else muted, align=anchor, lang=lang)
    draw.line(divider, fill=line, width=2)
    _text(draw, (text_x, h - 46), copy["theme_label"], small_f, accent,
          align=anchor, lang=lang)

    main_left = side_w + 60 if not rtl else 60
    main_right = w - side_w - 60 if rtl else w - 60
    _text(draw, (main_right if rtl else main_left, 26), copy["title"], head_f, fg,
          align=anchor, lang=lang)

    # رسالة المستخدم على اليمين دايمًا، ورد كيميت على الشمال
    main_w = w - side_w - 120
    user_font, user_w = _fit(draw, copy["user"], lang, main_w)
    ux1, uy0 = (w - side_w - 44 if rtl else w - 44), 130
    draw.rounded_rectangle([ux1 - user_w, uy0, ux1, uy0 + 76], radius=18, fill=bubble_out)
    _text(draw, (ux1 - user_w + 28, uy0 + 22), copy["user"], user_font, fg,
          align="left", lang=lang)
    _text(draw, (ux1, uy0 + 84), copy["time"], small_f, muted, align="right", lang=lang)

    rx0, ry0 = (60 if rtl else side_w + 40), 250
    reply_font, reply_w = _fit(draw, copy["reply"], lang, main_w)
    draw.rounded_rectangle([rx0, ry0, rx0 + reply_w, ry0 + 76], radius=18, fill=bubble_in)
    draw.rounded_rectangle([rx0, ry0, rx0 + 5, ry0 + 76], radius=3, fill=accent)
    _text(draw, (rx0 + 28, ry0 + 22), copy["reply"], reply_font, fg,
          align="left", lang=lang)
    _text(draw, (rx0 + 12, ry0 + 84), copy["brand"], small_f, accent,
          align="left", lang=lang)

    sy0 = 380
    second_font, second_w = _fit(draw, copy["second"], lang, main_w)
    draw.rounded_rectangle([rx0, sy0, rx0 + second_w, sy0 + 76], radius=18, fill=bubble_in)
    draw.rounded_rectangle([rx0, sy0, rx0 + 5, sy0 + 76], radius=3, fill=accent)
    _text(draw, (rx0 + 28, sy0 + 22), copy["second"], second_font, fg,
          align="left", lang=lang)

    box_left = side_w + 40 if not rtl else 40
    box_right = w - side_w - 40 if rtl else w - 40
    box_top = h - 140
    draw.rounded_rectangle([box_left, box_top, box_right, box_top + 74],
                           radius=20, fill=_mix(bg, fg, 0.06), outline=line, width=2)
    if rtl:
        _text(draw, (box_right - 70, box_top + 22), copy["placeholder"], body_f, muted,
              align="right", lang=lang)
    else:
        _text(draw, (box_left + 70, box_top + 22), copy["placeholder"], body_f, muted,
              align="left", lang=lang)
    send_x = box_left + 40 if rtl else box_right - 40
    draw.ellipse([send_x - 25, box_top + 12, send_x + 25, box_top + 62], fill=accent)
    direction = 1 if rtl else -1
    draw.line([send_x + 10 * direction, box_top + 24, send_x - 2 * direction, box_top + 37],
              fill=bg, width=4)
    draw.line([send_x - 2 * direction, box_top + 37, send_x + 10 * direction, box_top + 50],
              fill=bg, width=4)
    _text(draw, (box_right - 26 if rtl else box_left + 26, box_top + 84),
          copy["footer"], small_f, muted,
          align="right" if rtl else "left", lang=lang)

    img.save(out_path)
    return out_path


def main() -> int:
    out = "/downloads/kemet-themes"
    os.makedirs(out, exist_ok=True)
    wanted = [(("cleopatra_royal", "dark"), "ar"), (("cleopatra_sun", "light"), "ar"),
              (("cleopatra", "light"), "ar"), (("cleopatra", "dark"), "ar"),
              (("nile", "dark"), "ar"), (("lapis", "light"), "ar"),
              (("papyrus", "light"), "ar"),
              (("cleopatra", "dark"), "en"), (("cleopatra", "light"), "en"),
              (("nile", "dark"), "ja"), (("cleopatra", "light"), "ja")]
    for (palette, mode), lang in wanted:
        path = os.path.join(out, f"window-{palette}-{mode}-{lang}.png")
        print(draw_window(palette, mode, path, lang=lang))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
