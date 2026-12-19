"""كليوباترا — معاينتين للشخصية + أنيميشن قصير لكل واحدة.

مفيش مزوّد بفلوس: الرسم بـPillow على الجهاز، والأنيميشن GIF + MP4 بـffmpeg.
الشكلين من كود واحد ببارامترات: A طابع هندسي (تركواز/ذهب)، B طابع بردية (لازوردي/ورق بردي).
"""
from __future__ import annotations

import math
import os

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W = 900
SS = 3
S = W * SS

GOLD = (212, 175, 55)
GOLD_L = (242, 216, 122)
LAPIS = (36, 72, 140)
TEAL = (16, 74, 76)
INK = (26, 26, 30)
SKIN_A = (198, 148, 106)
SKIN_B = (216, 170, 128)

FONT_A = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
FONT_B = "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf"


def ar(text: str, size: int, style: str = "a"):
    """نص عربي جاهز للرسم: Pillow مع libraqm بيشكّل وي رتّب لوحده."""
    path = FONT_A if style == "a" else FONT_B
    try:
        return ImageFont.truetype(path, size), text.replace(" — ", "، ")
    except OSError:
        return ImageFont.load_default(), text.replace(" — ", "، ")


def rr(d, box, radius, fill=None, outline=None, width=0):
    d.rounded_rectangle([int(v) for v in box], radius=int(radius), fill=fill,
                        outline=outline, width=int(width))


def ellipse(d, box, fill=None, outline=None, width=0):
    d.ellipse([int(v) for v in box], fill=fill, outline=outline, width=int(width))


def poly(d, pts, fill=None, outline=None, width=0):
    d.polygon([(int(x), int(y)) for x, y in pts], fill=fill, outline=outline, width=int(width))


def vgrad(size, top, bottom):
    w, h = size
    base = Image.new("RGB", (1, h))
    px = base.load()
    for y in range(h):
        t = y / max(h - 1, 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return base.resize((w, h), Image.BILINEAR)


def background(style: str) -> Image.Image:
    if style == "a":
        img = vgrad((S, S), (11, 50, 52), (5, 20, 24)).convert("RGB")
        d = ImageDraw.Draw(img)
        for i in range(0, S, S // 16):
            d.line([(i, 0), (i, S)], fill=(20, 70, 72), width=SS)
        for j in range(0, S, S // 16):
            d.line([(0, j), (S, j)], fill=(20, 70, 72), width=SS)
        # شريط هيروغليفي
        rr(d, (S * 0.07, S * 0.035, S * 0.93, S * 0.10), S * 0.010,
           fill=(8, 38, 40), outline=GOLD, width=2 * SS)
        for k in range(9):
            x = S * 0.10 + k * S * 0.092
            cy = S * 0.068
            if k % 3 == 0:
                ellipse(d, (x, cy - S * 0.014, x + S * 0.026, cy + S * 0.014),
                        outline=GOLD_L, width=2 * SS)
            elif k % 3 == 1:
                d.line([(x + S * 0.013, cy - S * 0.015), (x + S * 0.013, cy + S * 0.015)],
                       fill=GOLD_L, width=2 * SS)
                d.line([(x, cy), (x + S * 0.026, cy)], fill=GOLD_L, width=2 * SS)
            else:
                poly(d, [(x, cy + S * 0.015), (x + S * 0.013, cy - S * 0.015),
                         (x + S * 0.026, cy + S * 0.015)], outline=GOLD_L, width=2 * SS)
    else:
        img = vgrad((S, S), (248, 238, 212), (233, 216, 182)).convert("RGB")
        d = ImageDraw.Draw(img)
        for j in range(0, S, S // 44):
            d.line([(0, j), (S, j)], fill=(223, 204, 168), width=SS)
        rr(d, (S * 0.06, S * 0.035, S * 0.94, S * 0.10), S * 0.026,
           fill=(242, 229, 200), outline=LAPIS, width=3 * SS)
        for k in range(7):
            x = S * 0.11 + k * S * 0.125
            cy = S * 0.068
            ellipse(d, (x, cy - S * 0.013, x + S * 0.024, cy + S * 0.013),
                    outline=LAPIS, width=2 * SS)
            d.line([(x + S * 0.012, cy + S * 0.013), (x + S * 0.012, cy + S * 0.026)],
                   fill=LAPIS, width=2 * SS)
    return img


def draw_character(style: str, t: float) -> Image.Image:
    img = background(style)
    d = ImageDraw.Draw(img, "RGBA")
    ph = t * 2 * math.pi
    bob = math.sin(ph) * S * 0.005
    glow = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(ph * 2))
    blink = (t % 1.0) > 0.90
    tap = math.sin(ph * 4) * S * 0.004

    if style == "a":
        skin, headdress, dress, accent = SKIN_A, GOLD, (247, 244, 236), TEAL
        head_w, head_h = S * 0.26, S * 0.30
        head_cx, head_cy = S * 0.50, S * 0.33 + bob
        shoulder_y = head_cy + head_h * 0.98
        lid_top, lid_bot = S * 0.545, S * 0.735
        lid_x0, lid_x1 = S * 0.285, S * 0.715
        stripe_col = accent
    else:
        skin, headdress, dress, accent = SKIN_B, LAPIS, (252, 248, 238), GOLD
        head_w, head_h = S * 0.32, S * 0.34
        head_cx, head_cy = S * 0.50, S * 0.355 + bob
        shoulder_y = head_cy + head_h * 0.98
        lid_top, lid_bot = S * 0.565, S * 0.745
        lid_x0, lid_x1 = S * 0.255, S * 0.745
        stripe_col = GOLD_L

    # مكتب
    desk_y = S * 0.775
    rr(d, (S * 0.04, desk_y, S * 0.96, S * 0.895), S * 0.016,
       fill=(52, 40, 32) if style == "a" else (176, 140, 96))
    rr(d, (S * 0.04, desk_y, S * 0.96, desk_y + S * 0.016), S * 0.008,
       fill=GOLD if style == "a" else LAPIS)

    # الجسم والكتفين
    poly(d, [(head_cx - head_w * 1.35, desk_y + S * 0.01),
             (head_cx - head_w * 0.85, shoulder_y),
             (head_cx + head_w * 0.85, shoulder_y),
             (head_cx + head_w * 1.35, desk_y + S * 0.01)], fill=dress)
    # جيب/شريط على الفستان
    strip_top = min(shoulder_y + head_h * 0.55, desk_y - S * 0.02)
    rr(d, (head_cx - head_w * 0.10, strip_top,
           head_cx + head_w * 0.10, desk_y), S * 0.006,
       fill=(236, 230, 214) if style == "a" else (238, 232, 214))

    # الرقبة
    rr(d, (head_cx - head_w * 0.16, head_cy + head_h * 0.34,
           head_cx + head_w * 0.16, shoulder_y + head_h * 0.16),
       head_w * 0.12, fill=skin)

    # الطوق
    collar_y = shoulder_y + head_h * 0.02
    for i, col in enumerate([headdress, accent, GOLD_L, accent]):
        half = head_w * (0.72 - i * 0.11)
        rr(d, (head_cx - half, collar_y + i * S * 0.016,
               head_cx + half, collar_y + (i + 1) * S * 0.016 + S * 0.004),
           S * 0.006, fill=col)

    # غطاء الرأس: تاج + خصلتين على الجانبين
    crown_top = head_cy - head_h * 0.78
    rr(d, (head_cx - head_w * 0.80, crown_top,
           head_cx + head_w * 0.80, head_cy - head_h * 0.20),
       head_w * 0.30, fill=headdress)
    for sign in (-1, 1):
        x0 = head_cx + sign * head_w * 0.54
        x1 = head_cx + sign * head_w * 0.90
        rr(d, (min(x0, x1), head_cy - head_h * 0.30, max(x0, x1), shoulder_y + head_h * 0.06),
           head_w * 0.18, fill=headdress)
        # خطوط النمس
        for k in range(6):
            y = head_cy - head_h * 0.26 + k * head_h * 0.15
            if y > shoulder_y + head_h * 0.02:
                break
            d.line([(min(x0, x1) + S * 0.004, y), (max(x0, x1) - S * 0.004, y)],
                   fill=stripe_col, width=int(S * 0.008))
    # خطوط التاج
    for k in range(3):
        y = crown_top + S * 0.012 + k * S * 0.018
        d.line([(head_cx - head_w * 0.74, y), (head_cx + head_w * 0.74, y)],
               fill=stripe_col, width=int(S * 0.008))

    # الوش
    ellipse(d, (head_cx - head_w * 0.50, head_cy - head_h * 0.46,
                head_cx + head_w * 0.50, head_cy + head_h * 0.50), fill=skin)
    ellipse(d, (head_cx - head_w * 0.42, head_cy + head_h * 0.08,
                head_cx - head_w * 0.16, head_cy + head_h * 0.26),
            fill=(188, 118, 98, 60))
    ellipse(d, (head_cx + head_w * 0.16, head_cy + head_h * 0.08,
                head_cx + head_w * 0.42, head_cy + head_h * 0.26),
            fill=(188, 118, 98, 60))

    # عينين بالكحل
    eye_y = head_cy - head_h * 0.02
    eye_dx = head_w * 0.23
    rx, ry = head_w * 0.155, head_h * 0.095
    for sign in (-1, 1):
        cx = head_cx + sign * eye_dx
        if blink:
            d.line([(cx - rx, eye_y), (cx + rx, eye_y)], fill=INK, width=int(S * 0.006))
        else:
            ellipse(d, (cx - rx, eye_y - ry, cx + rx, eye_y + ry), fill=(252, 250, 246))
            ellipse(d, (cx - rx * 0.40, eye_y - ry * 0.60,
                        cx + rx * 0.40, eye_y + ry * 0.60), fill=INK)
            ellipse(d, (cx - rx * 0.20, eye_y - ry * 0.42,
                        cx + rx * 0.06, eye_y - ry * 0.10), fill=(255, 255, 255))
        d.line([(cx - rx * 1.02, eye_y - ry * 0.10), (cx + rx * 1.06, eye_y - ry * 0.02)],
               fill=INK, width=int(S * 0.0045))
        d.line([(cx + sign * rx * 1.02, eye_y - ry * 0.02),
                (cx + sign * rx * 1.40, eye_y - ry * 0.48)],
               fill=INK, width=int(S * 0.0045))
        d.arc([cx - rx, eye_y - ry * 2.5, cx + rx, eye_y - ry * 0.7],
              200, 340, fill=INK, width=int(S * 0.005))

    # أنف وفم
    d.line([(head_cx, eye_y + ry * 1.2), (head_cx - head_w * 0.025, eye_y + ry * 2.0)],
           fill=(148, 102, 72), width=int(S * 0.0045))
    mouth_y = head_cy + head_h * 0.26
    d.arc([head_cx - head_w * 0.13, mouth_y - head_h * 0.05,
           head_cx + head_w * 0.13, mouth_y + head_h * 0.05], 20, 160,
          fill=(150, 58, 68), width=int(S * 0.007))

    # صل مدى على الجبهة
    ux, uy = head_cx, crown_top + S * 0.004
    poly(d, [(ux, uy - S * 0.026), (ux + S * 0.017, uy + S * 0.004),
             (ux, uy + S * 0.012), (ux - S * 0.017, uy + S * 0.004)],
         fill=GOLD_L, outline=INK, width=SS)

    # حلق
    for sign in (-1, 1):
        ex = head_cx + sign * head_w * 0.50
        ellipse(d, (ex - S * 0.010, eye_y + ry * 1.5, ex + S * 0.010, eye_y + ry * 2.7),
                fill=GOLD_L, outline=GOLD, width=SS)

    # غطاء اللابتوب (الوش المقابل للطالب) بلمعة شغل
    rr(d, (lid_x0, lid_top + tap, lid_x1, lid_bot), S * 0.020,
       fill=(30, 33, 38), outline=(72, 78, 88), width=2 * SS)
    rr(d, (lid_x0 + S * 0.010, lid_top + S * 0.012 + tap, lid_x1 - S * 0.010, lid_bot - S * 0.012),
       S * 0.016, fill=(38, 42, 48))
    # شعار: عنخ مولّع
    lcx, lcy = (lid_x0 + lid_x1) / 2, (lid_top + lid_bot) / 2
    glow_col = (int(90 + 120 * glow), int(230 + 20 * glow), int(200 + 30 * glow))
    ellipse(d, (lcx - S * 0.030, lcy - S * 0.062, lcx + S * 0.030, lcy - S * 0.004),
            outline=glow_col, width=3 * SS)
    d.line([(lcx, lcy - S * 0.004), (lcx, lcy + S * 0.055)], fill=glow_col, width=4 * SS)
    d.line([(lcx - S * 0.032, lcy + S * 0.014), (lcx + S * 0.032, lcy + S * 0.014)],
           fill=glow_col, width=3 * SS)
    # مؤشر نشاط صغير
    for k in range(3):
        a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(ph * 2 + k))
        ellipse(d, (lcx - S * 0.020 + k * S * 0.020, lid_bot - S * 0.030,
                    lcx - S * 0.014 + k * S * 0.020, lid_bot - S * 0.024),
                fill=(int(120 + 100 * a), 240, 210, int(255 * a)))

    # الدراعين: كتف → حرف اللابتوب (باينين من الجانبين)
    for sign in (-1, 1):
        sh = (head_cx + sign * head_w * 0.80, shoulder_y + head_h * 0.16)
        hand = (head_cx + sign * (lid_x1 - lid_x0) * 0.30, lid_bot - S * 0.02 + tap)
        mid = (head_cx + sign * head_w * 1.20, (sh[1] + hand[1]) / 2)
        d.line([sh, mid], fill=skin, width=int(S * 0.034))
        d.line([mid, hand], fill=skin, width=int(S * 0.028))
        ellipse(d, (mid[0] - S * 0.017, mid[1] - S * 0.017,
                    mid[0] + S * 0.017, mid[1] + S * 0.017),
                outline=GOLD_L, width=2 * SS)

    # زخرفة على واجهة المكتب
    for k in range(6):
        x = S * 0.14 + k * S * 0.145
        y = desk_y + S * 0.055
        if k % 2 == 0:
            ellipse(d, (x, y - S * 0.010, x + S * 0.020, y + S * 0.010),
                    outline=GOLD_L if style == "a" else LAPIS, width=2 * SS)
        else:
            d.line([(x, y + S * 0.010), (x + S * 0.010, y - S * 0.010),
                    (x + S * 0.020, y + S * 0.010)],
                   fill=GOLD_L if style == "a" else LAPIS, width=2 * SS)

    # توهج الشاشة على الوش
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(layer)
    ellipse(gd, (head_cx - head_w * 0.70, head_cy - head_h * 0.20,
                 head_cx + head_w * 0.70, head_cy + head_h * 0.60),
            fill=(110, 235, 215, int(24 * glow)))
    layer = layer.filter(ImageFilter.GaussianBlur(S * 0.018))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


NAMES = {
    "a": ("كليوباترا — قصر الإسكندرية", "هندسي، تركواز وذهب، ملامح واقعية"),
    "b": ("كليوباترا — بردية", "قريب وودود، لازوردي وورق بردي، رأس أكبر"),
}


def with_label(img: Image.Image, style: str) -> Image.Image:
    d = ImageDraw.Draw(img)
    band_h = W * 0.088
    top = W - band_h
    if style == "a":
        d.rectangle([0, top, W, W], fill=(8, 26, 28))
        color = (240, 226, 178)
    else:
        d.rectangle([0, top, W, W], fill=(244, 233, 208))
        color = (44, 58, 92)
    title, sub = NAMES[style]
    f1, t1 = ar(title, int(W * 0.038), style)
    f2, t2 = ar(sub, int(W * 0.024), style)
    d.text((W / 2, top + band_h * 0.33), t1, font=f1, fill=color, anchor="mm")
    d.text((W / 2, top + band_h * 0.70), t2, font=f2, fill=color, anchor="mm")
    return img


def render(style: str, frame: int, frames: int) -> Image.Image:
    img = draw_character(style, frame / frames).resize((W, W), Image.LANCZOS)
    return with_label(img, style)


def main() -> int:
    frames = 36
    for style in ("a", "b"):
        os.makedirs(f"/downloads/cleopatra/{style}", exist_ok=True)
        still = render(style, 9, frames)
        still.save(f"/downloads/cleopatra/{style}/preview.png")
        imgs = []
        for f in range(frames):
            frame = render(style, f, frames)
            frame.save(f"/downloads/cleopatra/{style}/f{f:02d}.png")
            imgs.append(frame.convert("P", palette=Image.ADAPTIVE, colors=128))
        imgs[0].save(f"/downloads/cleopatra/{style}/loop.gif", save_all=True,
                     append_images=imgs[1:], duration=int(1000 / 18), loop=0, optimize=True)
        print("done", style)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
