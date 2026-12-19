#!/usr/bin/env python3
"""بند ١٤٠: دخان بعد كل نشر.

القرار من الدالة الأصلية `kemet_ext.storage_safety.post_deploy_integrity`:
لو النشر فشل والجداول مش سليمة → ممنوع نستأنف الترافيك. الفحص نفسه بيضرب
مسارات حقيقية على اللايف وبيطبع JSON واحد.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

# الجذر على المسار عشان `kemet_ext` يبقى قابل للاستيراد لو السكربت اتشغّل من scripts/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE = os.environ.get("KEMET_BASE", "https://<your-deployment>")
UA = "KEMET-smoke/1.0"
CHECKS = [
    # (الاسم، المسار، الميثود، الحالات المقبولة)
    ("health", "/health", "GET", (200,)),
    ("app_page", "/", "GET", (200,)),
    ("chat_route", "/api/chat/stream", "POST", (401, 403, 422)),
    ("secrets_doctor", "/api/doctor/secrets", "GET", (401, 403)),
    ("processes_doctor", "/api/doctor/processes", "GET", (401, 403)),
]


def _status(path: str, method: str = "GET") -> int:
    data = b"{}" if method == "POST" else None
    request = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"user-agent": UA, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except Exception:  # noqa: BLE001
        return 0


def main() -> dict:
    from kemet_ext.storage_safety import post_deploy_integrity

    results = {name: _status(path, method) for name, path, method, _ in CHECKS}
    passed = {name: results[name] in allowed for name, _, _, allowed in CHECKS}
    tables_ok = bool(passed.get("health"))
    decision = post_deploy_integrity(tables_ok=tables_ok,
                                     deploy_failed=not tables_ok)
    report = {
        "base": BASE,
        "checks": results,
        "passed": passed,
        "tables_ok": tables_ok,
        "decision": decision,
        "ok": bool(decision.get("resume_traffic")) and all(passed.values()),
    }
    print(json.dumps(report, ensure_ascii=False), flush=True)
    return report


if __name__ == "__main__":
    sys.exit(0 if main()["ok"] else 1)
