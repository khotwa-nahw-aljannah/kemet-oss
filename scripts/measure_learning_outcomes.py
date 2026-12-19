"""قياس محلل نواتج التعلم على داتا حقيقية من بنك الأسئلة.

الأسئلة والخيارات والإجابات الصحيحة والشرح كلهم من بنك حقيقي
(`kemet-eval-200-e3e43910.jsonl` من بوت الأسئلة). الخيارات الغلط مكتوبة في البنك
نفسه، فكل خيار غلط بيتعامل كإجابة طالب حقيقية ونشوف المحلل بيصنّفها إزاي.
"""
from __future__ import annotations

import ast
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.brain import learning_outcomes  # noqa: E402

BANK = pathlib.Path("/downloads/kemet-eval-200-e3e43910.jsonl")


def load() -> list[dict]:
    return [json.loads(line) for line in BANK.read_text(encoding="utf-8").splitlines() if line.strip()]


def options_of(row: dict) -> list[str]:
    raw = row.get("options")
    if isinstance(raw, list):
        return [str(item) for item in raw]
    try:
        return [str(item) for item in ast.literal_eval(str(raw))]
    except (ValueError, SyntaxError):
        return []


def main() -> int:
    rows = load()
    counts = {kind: 0 for kind in learning_outcomes.KINDS}
    undecided = 0
    total = 0
    samples = []
    for row in rows:
        correct = str(row.get("answer") or "")
        options = options_of(row)
        wrong = [option for option in options if option and option != correct]
        for option in wrong:
            verdict = learning_outcomes.classify(question=str(row.get("question") or ""),
                                                 correct=correct,
                                                 student_answer=option,
                                                 explanation=str(row.get("explanation") or ""))
            total += 1
            if verdict["kind"] in counts:
                counts[verdict["kind"]] += 1
            else:
                undecided += 1
            if len(samples) < 14 and total % 37 == 0:
                samples.append({"q": str(row.get("question"))[:70], "correct": correct[:40],
                                "wrong": option[:40], "kind": verdict["kind"],
                                "why": verdict["why"], "evidence": verdict["evidence"][:3]})
    print(json.dumps({
        "questions": len(rows),
        "wrong_answers_classified": total,
        "counts": counts,
        "undecided": undecided,
        "share": {kind: round(value / total, 3) for kind, value in counts.items()} if total else {},
        "samples": samples,
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
