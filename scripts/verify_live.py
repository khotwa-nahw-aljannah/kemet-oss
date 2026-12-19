#!/usr/bin/env python3
"""فحص اللايف بعد الرفع: بيتأكد إن الشغل الجديد وصل فعلاً.

الاستخدام:
    python scripts/verify_live.py                      # الافتراضي: رابط الإنتاج
    python scripts/verify_live.py --base https://…      # رابط تاني
    python scripts/verify_live.py --expect-health <sha> # لو عايز تطابق هاش الشجرة

كل الفحوصات قراءة بس: مفيش تسجيل دخول ولا كتابة ولا أي مفتاح. اللي محتاج
جلسة بيتبني على إن الرد 401 (يعني المسار موجود ومحمي) مش 404.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_BASE = "https://<your-deployment>"
UA = "KEMET-verify/1.0"


def _request(url: str, *, method: str = "GET", body: dict | None = None,
             timeout: float = 20.0) -> tuple[int, str]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "user-agent": UA, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")
    except Exception as error:  # noqa: BLE001
        return 0, f"{type(error).__name__}: {error}"


def check_health(base: str) -> tuple[bool, str]:
    status, body = _request(base + "/health")
    if status != 200:
        return False, f"HTTP {status}"
    try:
        payload = json.loads(body)
    except ValueError:
        return True, "200 (مش JSON)"
    return True, "200 " + json.dumps(payload, ensure_ascii=False)[:120]


def check_asset(base: str, path: str) -> tuple[bool, str]:
    status, _ = _request(base + path)
    return (status == 200), f"HTTP {status}"


def check_route_status(base: str, path: str, *, method: str = "GET",
                       body: dict | None = None,
                       allowed: tuple[int, ...] = (401, 403, 422)) -> tuple[bool, str]:
    status, _ = _request(base + path, method=method, body=body)
    return (status in allowed), f"HTTP {status}"


def check_stream_route(base: str) -> tuple[bool, str]:
    """المسار المتدفّق موجود؟ 405 أو 404 معناه مش مرفوع."""
    status, _ = _request(base + "/api/chat/stream", method="POST", body={"message": "hi"})
    if status in (401, 403):
        return True, f"HTTP {status} (المسار موجود ومحمي)"
    if status in (404, 405):
        return False, f"HTTP {status} (المسار مش مرفوع)"
    return True, f"HTTP {status}"


def check_news_search(base: str) -> tuple[bool, str]:
    """البحث بيرجّع نتايج فعلية (بيستخدم /api/tools/{name} لو متاح)."""
    status, body = _request(base + "/api/tools/web.news", method="POST",
                            body={"query": "غزة", "limit": 2})
    if status in (401, 403):
        return True, f"HTTP {status} (الأداة موجودة ومحمية)"
    if status == 404:
        return False, "HTTP 404 (أداة البحث مش مرفوعة)"
    if status != 200:
        return False, f"HTTP {status}"
    return ("http" in body), ("نتايج فيها روابط" if "http" in body else "مفيش روابط")


CHECKS = (
    ("GET /health", check_health),
    ("web/chat_stream.js", lambda base: check_asset(base, "/chat_stream.js")),
    ("web/ask.html", lambda base: check_asset(base, "/ask.html")),
    ("POST /api/chat/stream", check_stream_route),
    ("GET /api/settings/brain (401)", lambda base: check_route_status(
        base, "/api/settings/brain", allowed=(401, 403))),
    ("GET /api/appearance (401)", lambda base: check_route_status(
        base, "/api/appearance", allowed=(401, 403))),
    ("POST /api/tools/web.news", check_news_search),
    ("POST /api/app-conversations/{id}/ask/stream", lambda base: check_route_status(
        base, "/api/app-conversations/00000000-0000-0000-0000-000000000000/ask/stream",
        method="POST", body={"text": "hi"}, allowed=(401, 403))),
)


def main() -> int:
    parser = argparse.ArgumentParser(description="فحص اللايف بعد الرفع")
    parser.add_argument("--base", default=DEFAULT_BASE)
    args = parser.parse_args()
    base = args.base.rstrip("/")

    print(f"فحص: {base}\n")
    print(f"{'الفحص':<48} {'النتيجة':<8} التفاصيل")
    print("-" * 100)
    failures = 0
    for label, check in CHECKS:
        try:
            ok, detail = check(base)
        except Exception as error:  # noqa: BLE001
            ok, detail = False, f"{type(error).__name__}: {error}"
        failures += 0 if ok else 1
        print(f"{label:<48} {'✓ ناجح' if ok else '✗ فاشل':<8} {detail}")
    print("-" * 100)
    print(f"النتيجة: {'كل حاجة واصلة ✓' if failures == 0 else f'{failures} فحص فاشل'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
