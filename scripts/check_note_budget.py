"""بوابة خط الأساس لتراكم الملاحظات: أي فحص جديد يتراجع، البوابة تفشل.

الأرقام المرجعية (١٦ ديسمبر):
  ردود صحيحة  → صفر ملاحظات (صفر إيجاب كاذب)
  ردود بخطأ   → متوسط ≤ ٢ ملاحظة/رد · زيادة ≤ ٢٠٪ من طول الرد · كشف ≥ ٥٠٪

الاستخدام: PYTHONPATH=. python scripts/check_note_budget.py
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from scripts.measure_note_budget import measure, pick, error_reply, good_reply  # noqa: E402

MAX_AVG_NOTES = 2.0
MAX_ADDED_PCT = 20.0
MIN_DETECTION = 0.5


def run() -> dict:
    rows = pick()
    correct = measure([(row['question'], good_reply(row)) for row in rows])
    broken = measure([(row['question'], error_reply(row)) for row in rows])
    detection = round(broken['replies_changed'] / broken['replies'], 2) if broken['replies'] else 0.0
    problems = []
    if correct['avg_notes'] > 0:
        problems.append(f"إيجاب كاذب على ردود صح: {correct['avg_notes']} ملاحظة/رد")
    if broken['avg_notes'] > MAX_AVG_NOTES:
        problems.append(f"متوسط الملاحظات {broken['avg_notes']} > {MAX_AVG_NOTES}")
    if broken['added_pct'] > MAX_ADDED_PCT:
        problems.append(f"الزيادة {broken['added_pct']}% > {MAX_ADDED_PCT}%")
    if detection < MIN_DETECTION:
        problems.append(f"الكشف {detection} < {MIN_DETECTION}")
    return {"questions": len(rows), "correct": correct, "with_error": broken,
            "detection": detection, "problems": problems}


def main() -> int:
    report = run()
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if report["problems"]:
        print("فشل خط الأساس: " + " · ".join(report["problems"]), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
