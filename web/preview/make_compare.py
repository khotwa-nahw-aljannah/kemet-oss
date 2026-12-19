"""يبني صور مقارنة قبل/بعد (جنب بعض) من لقطات المعاينة."""
import os

from PIL import Image, ImageDraw

SHOTS = "/downloads/shots"
OUT = "/downloads/shots/compare"
PAIRS = [
    ("01-desktop-welcome", 700),
    ("02-desktop-chat", 700),
    ("06-mobile-list", 380),
    ("07-mobile-chat", 380),
    ("09-intro-frame", 380),
]
GAP = 18
PAD = 18
LABEL_H = 30


def load(path, width):
    image = Image.open(path).convert("RGB")
    ratio = width / image.width
    return image.resize((width, int(image.height * ratio)), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, width in PAIRS:
        before = load(os.path.join(SHOTS, "before", name + ".png"), width)
        after = load(os.path.join(SHOTS, "after", name + ".png"), width)
        height = max(before.height, after.height)
        canvas = Image.new(
            "RGB",
            (before.width + after.width + GAP + PAD * 2, height + LABEL_H + PAD * 2),
            (14, 15, 22),
        )
        canvas.paste(before, (PAD, PAD + LABEL_H))
        canvas.paste(after, (PAD + before.width + GAP, PAD + LABEL_H))
        draw = ImageDraw.Draw(canvas)
        draw.text((PAD + 4, PAD + 8), "BEFORE", fill=(150, 155, 170))
        draw.text((PAD + before.width + GAP + 4, PAD + 8), "AFTER", fill=(227, 192, 90))
        out = os.path.join(OUT, name.replace("-frame", "") + "-before-after.png")
        canvas.save(out, "PNG", optimize=True)
        print(out, canvas.size, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
