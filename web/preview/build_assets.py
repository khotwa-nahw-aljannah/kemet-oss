"""يبني أصول هوية كليوباترا في web/media و web/icons من الصورة المعتمدة.

الصورة المعتمدة: design/cleopatra-pharaonic-v1-night-screen-glow.png
الفيديو المعتمد: design/cleopatra-flow/kemet-flow-video.mp4 (بيتقص لثانيتين بالـffmpeg بره السكربت)

بيتشغل من جذر الشجرة: python3 web/preview/build_assets.py
"""
import os

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "design", "cleopatra-pharaonic-v1-night-screen-glow.png")
MEDIA = os.path.join(ROOT, "web", "media")
ICONS = os.path.join(ROOT, "web", "icons")
OBSIDIAN = (10, 11, 20)
GOLD = (227, 192, 90)


def portrait(src):
    """بورتريه كامل بحواف ذايبة في الأسود — للشاشة الترحيبية والإنترو."""
    w, h = src.size
    vig = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vig).ellipse(
        [-w * 0.25, -h * 0.15, w * 1.25, h * 1.05], fill=255
    )
    vig = vig.filter(ImageFilter.GaussianBlur(90))
    black = Image.new("RGB", (w, h), OBSIDIAN)
    out = Image.composite(src, black, vig)
    out.save(os.path.join(MEDIA, "cleopatra-portrait.webp"), "WEBP", quality=88, method=6)
    out.save(os.path.join(MEDIA, "cleopatra-portrait.jpg"), "JPEG",
             quality=86, optimize=True, progressive=True)


def icon(face, size, pad_ratio, path):
    """أيقونة: وش كليوباترا في دايرة على أوبسيديان بحلقة ذهب."""
    canvas = Image.new("RGB", (size, size), OBSIDIAN)
    inner = max(8, int(size * (1 - pad_ratio * 2)))
    art = face.resize((inner, inner), Image.LANCZOS)
    mask = Image.new("L", (inner, inner), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, inner - 1, inner - 1], fill=255)
    canvas.paste(art, ((size - inner) // 2, (size - inner) // 2), mask)
    ring = max(2, int(size * 0.022))
    off = (size - inner) // 2 - ring // 2
    ImageDraw.Draw(canvas).ellipse(
        [off, off, size - 1 - off, size - 1 - off], outline=GOLD, width=ring
    )
    canvas.save(path, "PNG", optimize=True)


def main():
    src = Image.open(SRC).convert("RGB")
    portrait(src)
    face = src.crop((145, 75, 535, 465))
    for size, name in ((64, "cleopatra-avatar-64.webp"),
                       (128, "cleopatra-avatar-128.webp"),
                       (256, "cleopatra-avatar-256.webp")):
        face.resize((size, size), Image.LANCZOS).save(
            os.path.join(MEDIA, name), "WEBP", quality=88, method=6
        )
    icon(face, 512, 0.06, os.path.join(ICONS, "icon-512.png"))
    icon(face, 192, 0.06, os.path.join(ICONS, "icon-192.png"))
    icon(face, 180, 0.06, os.path.join(ICONS, "icon-180.png"))
    icon(face, 512, 0.15, os.path.join(ICONS, "icon-maskable-512.png"))
    icon(face, 32, 0.0, os.path.join(ICONS, "favicon-32.png"))
    for folder, names in ((MEDIA, ("cleopatra-portrait.webp", "cleopatra-portrait.jpg",
                                   "cleopatra-avatar-64.webp", "cleopatra-avatar-128.webp",
                                   "cleopatra-avatar-256.webp")),
                          (ICONS, tuple(sorted(os.listdir(ICONS))))):
        for name in names:
            print(folder, name, os.path.getsize(os.path.join(folder, name)))


if __name__ == "__main__":
    main()
