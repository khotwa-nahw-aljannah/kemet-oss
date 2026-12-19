"""Draw the daily study table to a PNG file.

Usage:
    python scripts/make_study_table.py --out /tmp/study.png
    python scripts/make_study_table.py --out /tmp/study.png \
        --day 2026-12-05 --start 16:00 \
        --row "رياضيات:45:30" --row "فيزياء:45:30" --row "كيمياء:30:30"
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.study_table import (  # noqa: E402
    Plan,
    Row,
    StudyTableError,
    build_schedule,
    plan_from_payload,
    render,
)


def parse_rows(values: list[str]) -> list[Row]:
    rows = []
    for value in values:
        parts = value.split(":")
        subject = parts[0].strip()
        if not subject:
            continue
        rows.append(
            Row(
                subject=subject,
                study_minutes=int(parts[1]) if len(parts) > 1 else 45,
                solve_minutes=int(parts[2]) if len(parts) > 2 else 30,
            )
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--day", default=None, help="YYYY-MM-DD, default today")
    parser.add_argument("--start", default="16:00")
    parser.add_argument("--row", action="append", default=[], help="subject:study:solve")
    parser.add_argument("--verse", default=None)
    parser.add_argument("--encouragement", default=None)
    args = parser.parse_args()

    payload = {
        "day": args.day or date.today().isoformat(),
        "start_time": args.start,
        "rows": [
            {
                "subject": row.subject,
                "study_minutes": row.study_minutes,
                "solve_minutes": row.solve_minutes,
            }
            for row in parse_rows(args.row)
            or [
                Row("رياضيات", 45, 30),
                Row("فيزياء", 45, 30),
                Row("كيمياء", 30, 30),
            ]
        ],
    }
    if args.verse:
        payload["verse"] = args.verse
    if args.encouragement:
        payload["encouragement"] = args.encouragement

    try:
        plan = plan_from_payload(payload)
        png = render(plan)
    except StudyTableError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    Path(args.out).write_bytes(png)

    for item in build_schedule(plan):
        print(f"{item['start']} - {item['end']}  {item['subject']}")
    print(f"wrote {args.out} ({len(png)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
