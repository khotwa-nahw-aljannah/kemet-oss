"""بوابة سجل المصادر: صفر ادعاء منهجي بيعدّي بلا مصدر.

على ٢٠ سؤال حقيقي من بنك التقييم: أي رد فيه ادعاء منهجي ومفيش نتيجة استرجاع
لازم البوابة تمسكه. أي ادعاء بيعدّي بصمت = فشل.
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.brain import source_register  # noqa: E402

BANK = pathlib.Path("/downloads/kemet-eval-200-noopts-e0559659.jsonl")


def replies():
    rows = [json.loads(line) for line in BANK.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = []
    for row in rows[:20]:
        answer = str((row.get("rubric") or {}).get("correct") or "")
        answer = answer.split(":", 1)[1].strip() if ":" in answer else answer
        out.append(f"الكتاب بيقول في ص ٢٠ إن {answer}.")
    return out


def run() -> dict:
    unsupported = 0
    caught = 0
    for reply in replies():
        register = source_register.build(reply, [])
        if register["has_claim"]:
            unsupported += 1
            if register["unsupported"]:
                caught += 1
    return {"replies": len(replies()), "claims_without_source": unsupported,
            "caught": caught, "passed_silently": unsupported - caught}


def main() -> int:
    report = run()
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if report["passed_silently"]:
        print(f"فشل: {report['passed_silently']} ادعاء عدّى بلا مصدر", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
