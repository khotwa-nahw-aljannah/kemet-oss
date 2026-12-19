"""بيتحقق من ادّعاءات جرد الـ٤١ بند (docs/AUDIT-49.md) مقابل الكود نفسه.

    python scripts/check_audit_rows.py            # جدول + ملخص
    python scripts/check_audit_rows.py --json

لكل صف: بياخد أسماء الدوال/الموديولات المذكورة في عمود «الدليل من الكود»
ويسأل سؤالين:
  ١) موجودة في الشجرة؟
  ٢) بتتنادى من مكان تاني غير تعريفها (مسار حقيقي)؟
الفرق بين الاتنين هو اللي الجرد بيسميه «مكتوبة بس مش شغالة».
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "AUDIT-49.md"
DISPOSITIONS = ROOT / "docs" / "UNWIRED-FUNCTIONS.md"
CODE_DIRS = ("app", "kemet_ext")
TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")


def rows() -> list[dict]:
    text = DOC.read_text(encoding="utf-8")
    found = re.findall(r"^\| (\d+) \| ([^|]+)\| ([^|]+)\| ([^|]+)\| ([^|]*)\|", text, re.M)
    return [{"n": n, "item": item.strip(), "status": status.strip(),
             "evidence": evidence.strip(), "note": note.strip()}
            for n, item, status, evidence, note in found]


def code_index() -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """(تعريفات، نداءات) لكل اسم دالة — من الكود بس، من غير tests."""
    defines: dict[str, list[str]] = {}
    calls: dict[str, list[str]] = {}
    for folder in CODE_DIRS:
        for path in (ROOT / folder).rglob("*.py"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            rel = str(path.relative_to(ROOT))
            for name in re.findall(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_]*)", text, re.M):
                defines.setdefault(name, []).append(rel)
            for name in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]{2,})\s*\(", text):
                calls.setdefault(name, []).append(rel)
    return defines, calls


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    defines, calls = code_index()
    items = rows()
    report = []
    for row in items:
        raw = TOKEN.findall(row["evidence"])
        # أسماء الدوال الحقيقية بس: اللي عندها تعريف في الشجرة.
        names = [name for name in dict.fromkeys(raw) if name in defines]
        defined = [name for name in names if name in defines]
        wired = []
        for name in defined:
            sites = [site for site in calls.get(name, [])
                     if site not in defines[name]]
            if sites:
                wired.append(name)
        report.append({**row, "names": names, "defined": defined,
                       "wired": wired,
                       "orphan": [name for name in defined if name not in wired],
                       "no_trace": [name for name in names if name not in defines]})

    orphans = [entry for entry in report if entry["orphan"]]
    untraced = [entry for entry in report if entry["names"] and not entry["defined"]]
    summary = {
        "rows": len(report),
        "with_named_evidence": len([entry for entry in report if entry["names"]]),
        "all_wired": len([entry for entry in report
                          if entry["names"] and entry["defined"]
                          and not entry["orphan"]]),
        "has_orphan": len(orphans),
        "no_trace": len(untraced),
        "orphan_names": sorted({name for entry in orphans for name in entry["orphan"]}),
    }

    if args.json:
        print(json.dumps({"summary": summary, "rows": report}, ensure_ascii=False, indent=1))
        return 0

    handled = set()
    if DISPOSITIONS.exists():
        text = DISPOSITIONS.read_text(encoding="utf-8")
        handled = set(re.findall(r"`([A-Za-z_][A-Za-z0-9_]{3,})`", text))
    unhandled = sorted({name for entry in orphans for name in entry["orphan"]
                        if name not in handled})
    summary["handled"] = len(handled)
    summary["unhandled"] = unhandled
    print(f"صفوف: {summary['rows']} · فيها دليل مسمّى: {summary['with_named_evidence']} · "
          f"كل أسمائها موصولة: {summary['all_wired']} · فيها دالة مكتوبة ومش موصولة: "
          f"{summary['has_orphan']} · أسماء مش موجودة أصلًا: {summary['no_trace']}")
    print(f"اتحكم عليها في UNWIRED-FUNCTIONS: {len(handled)} اسم · "
          f"لسه بلا حكم: {len(unhandled)}" + (f" → {' · '.join(unhandled)}" if unhandled else ""))
    if summary["orphan_names"]:
        print("مكتوبة ومش موصولة: " + " · ".join(summary["orphan_names"][:15]))
    for entry in orphans[:8]:
        print(f"  #{entry['n']} {entry['item'][:40]} → " + " · ".join(entry["orphan"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
