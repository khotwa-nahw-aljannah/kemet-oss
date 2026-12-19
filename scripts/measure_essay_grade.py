"""قياس تقدير الإجابة المقالية على داتا حقيقية من بنك الأسئلة.

الإجابة النموذجية = شرح البنك الحقيقي. بنقيس تلات حالات لكل سؤال:
كاملة (الشرح كله) · ناقصة (نص الشرح) · بره الموضوع (شرح سؤال تاني).
المطلوب: الكاملة > الناقصة > بره الموضوع، والكاملة مش صفر.
"""
from __future__ import annotations

import json
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.brain import essay_grade  # noqa: E402

BANK = pathlib.Path("/downloads/kemet-eval-200-e3e43910.jsonl")


def main() -> int:
    rows = [json.loads(line) for line in BANK.read_text(encoding="utf-8").splitlines() if line.strip()]
    full, half, off = [], [], []
    for index, row in enumerate(rows):
        question = str(row.get("question") or "")
        model = str(row.get("explanation") or "")
        if len(model.split()) < 12:
            continue
        other = str(rows[(index + 7) % len(rows)].get("explanation") or "")
        words = model.split()
        full.append(essay_grade.grade(question=question, model_answer=model,
                                      student_answer=model)["score"])
        half.append(essay_grade.grade(question=question, model_answer=model,
                                      student_answer=" ".join(words[: len(words) // 2]))["score"])
        off.append(essay_grade.grade(question=question, model_answer=model,
                                     student_answer=other)["score"])
    report = {
        "questions": len(full),
        "avg_full": round(statistics.mean(full), 2) if full else None,
        "avg_half": round(statistics.mean(half), 2) if half else None,
        "avg_off_topic": round(statistics.mean(off), 2) if off else None,
        "full_above_half": sum(1 for a, b in zip(full, half) if a > b),
        "full_above_off": sum(1 for a, b in zip(full, off) if a > b),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
