"""Make one vertical reel: draw the pictures, then cut them into video.

    python3 scripts/reel_make.py \
        --prompt "صورة مسجد على النيل وقت الفجر" \
        --prompt "صورة فانوس رمضان في شارع قديم" \
        --text "خطوة واحدة بس" \
        --out /downloads/reel.mp4

Each prompt is drawn through the normal KEMET image path, so the reel
gets the same free models, the same religious guard and the same reel
framing as a single picture. The video itself is local ffmpeg.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import image_gen, video_gen  # noqa: E402


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", action="append", default=[])
    parser.add_argument("--text", default="")
    parser.add_argument("--audio", default="")
    parser.add_argument("--seconds", type=float, default=4.0)
    parser.add_argument("--out", default="/downloads/reel.mp4")
    parser.add_argument("--keep", default="/downloads/reel-frames")
    args = parser.parse_args()

    frames = Path(args.keep)
    frames.mkdir(parents=True, exist_ok=True)
    pictures: list[Path] = []
    started = time.time()

    for index, prompt in enumerate(args.prompt, start=1):
        try:
            # Every frame of a reel is drawn at reel shape.
            image, spec = await image_gen.generate_for_text(prompt, vertical=True)
        except Exception as exc:
            print(json.dumps({"n": index, "ok": False,
                              "error": f"{type(exc).__name__}: {exc}"[:160]},
                             ensure_ascii=False))
            continue
        path = frames / f"p{index:02d}.jpg"
        path.write_bytes(image.data)
        pictures.append(path)
        print(json.dumps({"n": index, "ok": True, "provider": image.provider,
                          "size": [image.width, image.height],
                          "caption": spec.caption_ar}, ensure_ascii=False))

    if not pictures:
        print(json.dumps({"built": False, "why": "no picture was drawn"}))
        return 1

    out = video_gen.build_reel(
        pictures,
        Path(args.out),
        seconds_per_picture=args.seconds,
        text=args.text,
        audio=Path(args.audio) if args.audio else None,
    )
    size = out.stat().st_size
    print(json.dumps({
        "built": True,
        "out": str(out),
        "pictures": len(pictures),
        "bytes": size,
        "seconds": round(time.time() - started, 1),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
