"""تشغيل شريحة من اختبارات المشروع وتسجيل النتيجة التراكمية."""
from __future__ import annotations
import json, pathlib, subprocess, sys

PROGRESS = pathlib.Path("/tmp/suite_progress.json")
FILES = sorted(str(p) for p in pathlib.Path("tests").glob("test_*.py"))

def load():
    if PROGRESS.exists():
        return json.loads(PROGRESS.read_text())
    return {"done": [], "passed": 0, "failed": 0, "errors": []}

def main() -> int:
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 85.0
    state = load()
    remaining = [f for f in FILES if f not in state["done"]]
    if not remaining:
        print(json.dumps({**state, "remaining": 0, "complete": True}, ensure_ascii=False))
        return 0
    batch, spent = [], 0.0
    for name in remaining:
        batch.append(name)
        spent += 1.0
        if spent >= 20:  # ٢٠ ملف في الشريحة
            break
    cmd = ["/tmp/w_venv/bin/python", "-m", "pytest", *batch, "-q", "-p", "no:randomly",
           "--tb=line"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=budget)
    except subprocess.TimeoutExpired:
        print(json.dumps({"batch": len(batch), "line": "timeout — الشريحة اتعادت "
                          "للمرة الجاية", "passed": state["passed"],
                          "failed": state["failed"], "done": len(state["done"]),
                          "of": len(FILES)}, ensure_ascii=False))
        return 0
    tail = (proc.stdout or "").strip().splitlines()[-1:] or [""]
    line = tail[0]
    passed = failed = 0
    for part in line.replace(",", " ").split():
        if part.isdigit():
            continue
    import re
    m = re.search(r"(\d+) passed", line)
    if m: passed = int(m.group(1))
    m = re.search(r"(\d+) failed", line)
    if m: failed = int(m.group(1))
    m = re.search(r"(\d+) error", line)
    if m: failed += int(m.group(1))
    if "no tests ran" in line:
        state["done"].extend(batch)
    elif passed or failed:
        state["done"].extend(batch)
        state["passed"] += passed
        state["failed"] += failed
    if failed:
        state["errors"].append({"batch": batch, "line": line})
    PROGRESS.write_text(json.dumps(state, ensure_ascii=False))
    print(json.dumps({"batch": len(batch), "line": line, "passed": state["passed"],
                      "failed": state["failed"], "done": len(state["done"]),
                      "of": len(FILES)}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
