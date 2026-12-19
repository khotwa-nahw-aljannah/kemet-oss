"""بيتحقق من بنود REVIEW-CLOSED: كل بند ليه اختبار بالإشارة ولا لأ.

    python scripts/check_review_closed.py            # جدول + ملخص
    python scripts/check_review_closed.py --run      # ويشغّل الاختبارات المرجعية
    python scripts/check_review_closed.py --json

الحكم:
  موثّق   = فيه اختبار بينص على معرّف البند (px-x-y) → يمكن تتبّعه آليًا.
  بلا إشارة = البند مقفول في الملف بس مفيش اختبار بينص على معرّفه؛
              السلوك ممكن يكون متغطّي، بس مفيش دليل قابل للتتبّع.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "REVIEW-CLOSED.md"
TESTS = ROOT / "tests"


def rows() -> list[dict]:
    text = DOC.read_text(encoding="utf-8")
    found = re.findall(r"^\| (px-[0-9]+-[0-9]+) \| ([^|]+)\| ([^|]+)\|", text, re.M)
    return [{"id": pid, "topic": topic.strip(), "status": status.strip()}
            for pid, topic, status in found]


def cited() -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for path in sorted(TESTS.glob("test_*.py")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pid in set(re.findall(r"px-[0-9]+-[0-9]+", text)):
            index.setdefault(pid, []).append(path.name)
    return index


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    items = rows()
    index = cited()
    documented = [item for item in items if item["id"] in index]
    undocumented = [item for item in items if item["id"] not in index]
    files = sorted({name for item in documented for name in index[item["id"]]})

    report = {
        "items": len(items),
        "documented": len(documented),
        "undocumented": len(undocumented),
        "test_files": len(files),
        "undocumented_ids": [item["id"] for item in undocumented],
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0

    print(f"بنود: {report['items']} · موثّقة باختبار: {report['documented']} · "
          f"بلا إشارة: {report['undocumented']} · ملفات اختبار: {report['test_files']}")
    if undocumented:
        print("بلا إشارة: " + " · ".join(report["undocumented_ids"]))

    if args.run and files:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", *[f"tests/{name}" for name in files],
             "-q", "-p", "no:randomly", "--tb=no"],
            cwd=ROOT, capture_output=True, text=True,
        )
        tail = [line for line in result.stdout.splitlines() if "passed" in line or "failed" in line]
        print("تشغيل اختبارات البنود الموثّقة:", tail[-1] if tail else result.stdout[-300:])
        return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
