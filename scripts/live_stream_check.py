"""تجربة حقيقية واحدة على تيليجرام: إرسال ثم تحويل بـedit_text، مع تقرير بما حصل.

مش بيبعت حاجة من غير `--yes`. و`--check` بيتأكد من التوكن بس من غير أي إرسال.

    export KEMET_SECRET_TELEGRAM_PRIMARY='123456:AA...'
    python scripts/live_stream_check.py --check
    python scripts/live_stream_check.py --to 1553990478 --yes

بيطبع: معرّف الرسالة، عدد التحويلات، طول الرد النهائي، وأي خطأ بالنص الحقيقي.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kemet_ext.live_reply import LiveReply  # noqa: E402

ENV = "KEMET_SECRET_TELEGRAM_PRIMARY"
API = "https://api.telegram.org/bot{token}/{method}"
LIMIT = 4096

SAMPLE = ("تجربة كيميت — الرد ده المفروض يتحوّل وهو بيكتب. "
          "الجملة التانية بتتبعت بعد شوية. "
          "والجملة التالتة بتظهر في نفس الرسالة من غير رسالة جديدة.")


def _token() -> str:
    return os.environ.get(ENV, "").strip()


def _call(method: str, token: str, params: dict, timeout: int = 20) -> dict:
    data = urllib.parse.urlencode(params).encode()
    request = urllib.request.Request(API.format(token=token, method=method), data=data)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode())


def check() -> int:
    token = _token()
    if not token:
        print(f"✘ المتغير {ENV} مش موجود في البيئة — مفيش توكن")
        return 1
    if ":" not in token:
        print(f"✘ قيمة {ENV} مش بشكل توكن بوت (مفيهاش «:»)")
        return 1
    print(f"✔ التوكن موجود ({len(token)} حرف) — لسه مبعتناش حاجة")
    return 0


def run(chat_id: str, text: str, dry: bool = False) -> int:
    token = _token()
    if not token:
        print(f"✘ المتغير {ENV} مش موجود — مفيش إرسال")
        return 1
    if not chat_id:
        print("✘ مفيش chat id")
        return 1
    if dry:
        print(f"— بروفة: هتتبعت رسالة واحدة لـ{chat_id} بطول {len(text)} حرف")
        return 0

    sent = {"message_id": None, "edits": 0, "errors": []}

    def send(chunk: str) -> str:
        try:
            out = _call("sendMessage", token, {"chat_id": chat_id, "text": chunk})
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")[:200]
            sent["errors"].append(f"sendMessage HTTP {exc.code}: {body}")
            raise
        except Exception as exc:  # noqa: BLE001 - reported as-is
            sent["errors"].append(f"sendMessage: {type(exc).__name__}: {exc}")
            raise
        if not out.get("ok"):
            sent["errors"].append(f"sendMessage رفض: {out}")
            raise RuntimeError(out.get("description") or "sendMessage failed")
        sent["message_id"] = str(out["result"]["message_id"])
        return sent["message_id"]

    def edit(message_id: str, chunk: str) -> None:
        try:
            out = _call("editMessageText", token,
                        {"chat_id": chat_id, "message_id": message_id, "text": chunk})
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")[:200]
            sent["errors"].append(f"editMessageText HTTP {exc.code}: {body}")
            return
        except Exception as exc:  # noqa: BLE001
            sent["errors"].append(f"editMessageText: {type(exc).__name__}: {exc}")
            return
        if out.get("ok"):
            sent["edits"] += 1
        else:
            sent["errors"].append(f"editMessageText رفض: {out.get('description')}")

    reply = LiveReply(send, edit)
    pieces = [part.strip() + "." for part in text.split(".") if part.strip()]
    for piece in pieces:
        reply.feed(piece + " ")
    final = reply.finalize()

    print(f"message_id: {sent['message_id']}")
    print(f"عدد الرسايل: {final['sends']} (رسالة تانية بتتفتح لو عدّى حد الرسالة الواحدة)")
    print(f"عدد التحويلات: {final['edits']}")
    print(f"طول الرد النهائي: {len(reply.shown)} حرف")
    print(f"الرد النهائي: {reply.shown}")
    if final["failures"]:
        print(f"فشل في العرض: {final['failures']}")
    if sent["errors"]:
        print("أخطاء:")
        for err in sent["errors"]:
            print(f"  - {err}")
        return 1
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="تجربة إرسال وتحويل واحدة على تيليجرام")
    parser.add_argument("--check", action="store_true", help="افحص التوكن بس")
    parser.add_argument("--to", default="", help="chat id")
    parser.add_argument("--text", default=SAMPLE)
    parser.add_argument("--dry", action="store_true", help="بروفة من غير إرسال")
    parser.add_argument("--yes", action="store_true", help="تأكيد إنك عايز تبعت فعلًا")
    args = parser.parse_args(argv)

    if args.check:
        return check()
    if not args.yes:
        print("محتاج --yes عشان يبعت فعلًا. (--dry للبروفة، --check للتوكن)")
        return 2
    return run(args.to, args.text, dry=args.dry)


if __name__ == "__main__":
    raise SystemExit(main())
