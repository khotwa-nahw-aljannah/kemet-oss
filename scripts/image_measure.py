"""Measure the image path: how many draws succeed, how fast, how big.

Run from the project root. Writes one JSON line per prompt to
/tmp/image-measure.jsonl and the pictures to the given directory, so a run
that is cut short can be resumed and still be counted.

    python3 scripts/image_measure.py --out /downloads/measure --limit 12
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

from app import image_gen  # noqa: E402
from app.brain.client import OpenAIChatClient  # noqa: E402

PROMPTS = [
    "ارسملي مسجد صغير على النيل وقت الفجر",
    "صورة نخل على شاطئ البحر وقت الغروب",
    "اعمل خلفية سما زرقا فيها نجوم وهلال",
    "ارسملي مصحف مفتوح على حامل خشب في غرفة هادية",
    "صورة كوباية شاي بالنعناع على ترابيزة خشب",
    "اعمل صورة مطر على شباك وفانوس منور",
    "ارسملي منظر جبال وقت الشروق",
    "صورة زهور بيضا في أصيص",
    "اعمل صورة فانوس رمضان على طاولة",
    "ارسملي مركب شراعي على النيل",
    "صورة قطة نايمة في الشمس",
    "اعمل خلفية للقناة فيها مسجد وهلال",
]


# A second set, built from the words his own channel uses: hajj, the
# two holy mosques, iftar, du'a, the desert, Ramadan streets.
CHANNEL_PROMPTS = [
    "ارسملي الكعبة والناس حواليها في الحج",
    "صورة مسجد المدينة بقبة خضرا وقت الغروب",
    "اعمل خلفية للريلز فيها جنة فيها أنهار وفواكه",
    "صورة فانوس رمضان في شارع قديم بالليل",
    "ارسملي برق وسحاب في سما رمادية",
    "صورة منارة في الضلمة وقت أذان الفجر",
    "اعمل صورة سفرة إفطار فيها تمر ومية",
    "صورة يدين بتدعي في نور هادي",
    "ارسملي جمل على الرمل وقت المغرب",
    "صورة سراج منور على حيطة طوب",
    "اعمل صورة أطفال بيلعبوا في حوش شمس",
    "ارسملي واحة نخيل فيها مية",
]

PROMPT_SETS = {"default": PROMPTS, "channel": CHANNEL_PROMPTS}


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="/downloads/measure")
    parser.add_argument("--limit", type=int, default=len(PROMPTS))
    parser.add_argument("--no-brain", action="store_true")
    parser.add_argument("--set", dest="prompt_set", default="default",
                        choices=sorted(PROMPT_SETS))
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    log = Path("/tmp/image-measure.jsonl")

    client = None
    if not args.no_brain:
        client = OpenAIChatClient(
            base_url="https://text.pollinations.ai/openai",
            api_key="none",
            model="openai",
            max_tokens=400,
        )

    prompts = PROMPT_SETS[args.prompt_set]
    for index, prompt in enumerate(prompts[: args.limit], start=1):
        started = time.time()
        record = {"n": index, "prompt": prompt}
        try:
            spec = await image_gen.build_spec(prompt, client=client)
            record["prompt_by"] = spec.source
            record["prompt_en_chars"] = len(spec.prompt_en)
            image = await image_gen.generate(spec.prompt_en, size=1024)
            path = out / f"m{index:02d}.jpg"
            path.write_bytes(image.data)
            record.update(
                ok=True,
                provider=image.provider,
                bytes=len(image.data),
                side=image.width,
                path=str(path),
            )
        except Exception as exc:  # a failed draw is data, not a crash
            record.update(ok=False, error=f"{type(exc).__name__}: {exc}"[:200])
        record["seconds"] = round(time.time() - started, 1)
        with log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(json.dumps(record, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
