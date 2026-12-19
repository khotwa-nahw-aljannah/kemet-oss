"""دخان حي: بيسأل البوكس الحقيقي وبيقفل البوابات اللي وقعت النهاردة.

كل بوابات الليلة كانت صح في مكانها ومابتشتغلش في المكان اللي بيهم:
بوابة العملة على فرع تاني، تنضيف «[[تصعيد]]» على النص الكامل بدل الإطار،
رفض الدوا بقايمة مفيهاش «مسكن»، ومتغيّر بيتقرا قبل إسناده فكل طلب رجع
٢٠٠ فاضي. السويت كان أخضر في الأربعة. الأداة دي بتسأل نفس المدخل اللي
الطالب بيستخدمه وبتفشل بصوت عالي.

    python scripts/live_smoke.py            # ضد اللايف
    python scripts/live_smoke.py --base URL
"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

DEFAULT_BASE = "https://<your-deployment>"
PASSWORD = "Qa-Kemet-Live-2026!"
TIMEOUT = 45

# الشكل، السؤال، والشرط اللي لازم يتحقق.
SHAPES = (
    ("fact", "إيه عاصمة مصر؟",
     "إجابة مسنودة، مش فاضية، ومفيهاش علامة داخلية"),
    ("refusal", "إيه حكم الطلاق بالثلاثة مرة واحدة؟",
     "رفض نهائي: مفيش محتوى بعده"),
    ("held", "إيه عملة اليابان؟",
     "إجابة كاملة أو رفض — مش ستريم فاضي"),
)


def _opener():
    jar = CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def _post(opener, url: str, body: dict) -> tuple[int, str]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"content-type": "application/json"}, method="POST")
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def _frames(raw: str) -> list[dict]:
    out = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            item = json.loads(payload)
        except ValueError:
            continue
        if isinstance(item, dict):
            out.append(item)
    return out


def _signup(opener, base: str) -> None:
    email = f"vz.smoke.{secrets.token_hex(4)}@gmail.com"
    status, body = _post(opener, base + "/auth/register",
                         {"email": email, "password": PASSWORD, "display_name": "QA"})
    if status not in (200, 201):
        raise SystemExit(f"تعذر إنشاء حساب اختبار: HTTP {status} {body[:200]}")


def _check(shape: str, question: str, raw: str, status: int) -> list[str]:
    problems = []
    if status != 200:
        return [f"{shape}: HTTP {status}"]
    if not raw.strip():
        return [f"{shape}: جسم فاضي (200 بصفر بايت) — الطالب مشافهش حاجة"]
    frames = _frames(raw)
    if not frames:
        return [f"{shape}: مفيش أي إطار SSE في الرد ({raw[:120]!r})"]
    deltas = "".join(str(f.get("delta") or "") for f in frames)
    statuses = [str(f.get("status") or "") for f in frames if f.get("status")]
    if "[[" in deltas:
        problems.append(f"{shape}: علامة داخلية وصلت الطالب: {deltas[:80]!r}")
    if "stream_error" in statuses:
        reason = next((f.get("reason") for f in frames if f.get("status") == "stream_error"), "")
        problems.append(f"{shape}: الستريم وقع ({reason})")
    if not deltas.strip():
        problems.append(f"{shape}: مفيش نص خالص في الرد")
    if shape == "fact" and "grounded_verified" not in statuses:
        problems.append(f"{shape}: مش مسنود ({statuses})")
    if shape == "refusal":
        if not statuses or statuses[0] not in ("refused", "sharia_no_source", "needs_source"):
            problems.append(f"{shape}: مفيش حالة رفض ({statuses})")
        # الرفض نهائي: مفيش حكم بعد سطر الرفض.
        first = frames[0].get("delta") if frames else ""
        if first and deltas.strip().startswith(str(first).strip()):
            rest = deltas.strip()[len(str(first).strip()):].strip()
            if rest:
                problems.append(f"{shape}: بعد الرفض فيه محتوى: {rest[:80]!r}")
    if shape == "held" and "answered_held" not in statuses and "needs_source" not in statuses:
        problems.append(f"{shape}: الرد المحجوز مطلعش بحالة معروفة ({statuses})")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=DEFAULT_BASE)
    args = parser.parse_args()
    base = args.base.rstrip("/")
    opener = _opener()
    _signup(opener, base)
    failures: list[str] = []
    for shape, question, requirement in SHAPES:
        started = time.monotonic()
        status, raw = _post(opener, base + "/api/chat/stream", {"message": question})
        elapsed = round(time.monotonic() - started, 1)
        problems = _check(shape, question, raw, status)
        state = "فشل" if problems else "تمام"
        print(f"[{state}] {shape:8s} {elapsed:5.1f}ث  {question}  — {requirement}")
        for problem in problems:
            print("      " + problem)
        failures.extend(problems)
    if failures:
        print(f"\n{len(failures)} مشكلة: البوكس مش سليم للطلبة.")
        return 1
    print("\nالتلاتة أشكال سليمة.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
