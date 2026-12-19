"""Make one image from a sentence, with no key, and say who made it.

This is the honest smoke test for the image path, meant to be run on the
host that will really do the work (the Railway container), because the
question it answers is "does this box reach a free image provider at all".

    python3 scripts/image_selftest.py "اعمل صورة مسجد صغير على النيل بالليل"
    python3 scripts/image_selftest.py --out /tmp/pic.jpg --size 768 "قطة نايمة"

It writes the picture to disk and prints the provider, the English prompt
that was actually sent, and the Arabic caption the app would show.

The prompt writer is the app's own brain client when KEMET_LLM_* is set.
With no brain configured it falls back to Pollinations' free text endpoint
(no key, same 45-second pace limit), and if that is busy too the request
goes out in Arabic as written, which the free image models handle badly.
The output says which of the three happened, so a bad image is never
mistaken for a bad model.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import image_gen  # noqa: E402
from app.brain.client import OpenAIChatClient  # noqa: E402


def _brain_client() -> OpenAIChatClient | None:
    """The app's own brain when it is configured, else the free one."""
    base_url = (os.environ.get("KEMET_LLM_BASE_URL") or "").strip()
    model = (os.environ.get("KEMET_LLM_MODEL") or "").strip()
    api_key = (os.environ.get("KEMET_LLM_API_KEY") or "").strip()
    if base_url and model and api_key:
        return OpenAIChatClient(
            base_url=base_url, api_key=api_key, model=model, max_tokens=400
        )
    # Pollinations' text endpoint needs no key; the client wants one anyway,
    # so a placeholder goes in and the service ignores it.
    return OpenAIChatClient(
        base_url="https://text.pollinations.ai/openai",
        api_key="none",
        model="openai",
        max_tokens=400,
    )


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", help="what to draw, in Arabic or English")
    parser.add_argument("--out", default="", help="file to write")
    parser.add_argument("--size", type=int, default=768)
    parser.add_argument(
        "--no-brain",
        action="store_true",
        help="send the request as written, without writing an English prompt",
    )
    parser.add_argument(
        "--provider",
        default="",
        help="force one provider: workers_ai, pollinations or gemini",
    )
    args = parser.parse_args()

    if args.provider:
        os.environ[image_gen.ENV_PROVIDER] = args.provider

    described = image_gen.status()
    print("chain    : " + (" -> ".join(described["providers"]) or "none"))
    print("switch   : " + ("on" if described["enabled"] else "off"))
    print(
        "workers_ai: "
        + ("configured" if described["workers_ai_configured"] else "no token")
    )

    client = None if args.no_brain else _brain_client()
    try:
        image, spec = await image_gen.generate_for_text(
            args.prompt, client=client, size=args.size
        )
    except image_gen.ImageUnavailable as exc:
        print(f"FAILED: {exc}")
        return 1

    target = Path(args.out or f"image-{image.provider}.jpg")
    target.write_bytes(image.data)

    print(f"provider : {image.provider}")
    print(f"size     : {image.width}x{image.height} ({image.mime_type})")
    print(f"bytes    : {len(image.data)}")
    print(f"file     : {target.resolve()}")
    print(f"prompt   : {spec.prompt_en}")
    print(f"prompt by: {spec.source}")
    print(f"caption  : {spec.caption_ar}")
    print(f"limits   : {image_gen.HONEST_LIMITS_AR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
