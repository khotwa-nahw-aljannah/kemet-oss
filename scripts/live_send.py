"""Send one real message through a real provider adapter.

This is the proof tool: it builds the same adapter the delivery worker
builds, calls the provider's real HTTP API, and prints exactly what came
back. Nothing is written to the database.

    # Telegram
    export KEMET_SECRET_TELEGRAM_PRIMARY='123456:AA...'
    python scripts/live_send.py --provider telegram --to 123456789 \
        --text "KEMET live check"

    # WhatsApp Cloud API
    export KEMET_SECRET_WA_PRIMARY='{"access_token":"EAAG...","phone_number_id":"123456789012345"}'
    python scripts/live_send.py --provider whatsapp --to 201000000000 \
        --text "KEMET live check"

Use --check first to confirm the variables are present and the credential
parses, without sending anything.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.adapters.telegram import TelegramAdapter, TelegramAPIError  # noqa: E402
from app.adapters.vault import (  # noqa: E402
    SecretResolutionError,
    secret_resolver,
)
from app.adapters.whatsapp import WhatsAppAdapter, WhatsAppAPIError  # noqa: E402

DEFAULT_REFS = {
    "telegram": "env://KEMET_SECRET_TELEGRAM_PRIMARY",
    "whatsapp": "env://KEMET_SECRET_WA_PRIMARY",
}

HINTS = {
    "telegram:401": (
        "The bot token was rejected. Copy it again from @BotFather "
        "(the whole string, including the part before the colon)."
    ),
    "telegram:400:chat not found": (
        "The chat id is wrong, or the bot has never been started by that "
        "person. Open the bot in Telegram, press Start, and use the chat id "
        "from https://api.telegram.org/bot<token>/getUpdates."
    ),
    "telegram:403": (
        "The recipient blocked the bot, or the bot was removed from the "
        "group."
    ),
    "whatsapp:401": (
        "The access token was rejected. A test token from the app dashboard "
        "expires after about 24 hours; generate a fresh one."
    ),
    "whatsapp:190": (
        "The access token is invalid or expired. Generate a new one in "
        "WhatsApp > API Setup."
    ),
    "whatsapp:131030": (
        "The recipient number is not in the test allow-list. Add and verify "
        "it under WhatsApp > API Setup > Manage phone number list (up to 5 "
        "numbers on the free test number)."
    ),
    "whatsapp:131047": (
        "Free-form text is only allowed inside the 24-hour service window. "
        "The recipient has to message the business number first, or you send "
        "an approved template instead."
    ),
    "whatsapp:100": (
        "A parameter was refused, usually the phone number id or the "
        "recipient format. Use digits only, with country code and no plus."
    ),
}


def hint_for(provider: str, status_code: int | None, message: str) -> str | None:
    if status_code is None:
        return None

    exact = HINTS.get(f"{provider}:{status_code}:{message.strip().lower()}")
    if exact:
        return exact

    lowered = message.lower()
    for key, value in HINTS.items():
        parts = key.split(":")
        if len(parts) == 3 and parts[0] == provider and parts[1] == str(status_code):
            if parts[2] in lowered:
                return value

    return HINTS.get(f"{provider}:{status_code}")


async def resolve_credential(reference: str) -> str:
    return await secret_resolver.resolve(reference)


def build_adapter(provider: str, credential: str, args):
    if provider == "telegram":
        return TelegramAdapter(credential=credential)

    return WhatsAppAdapter(
        credential=credential,
        phone_number_id=args.phone_number_id,
        api_version=args.api_version,
    )


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True, choices=["telegram", "whatsapp"])
    parser.add_argument("--to", help="Telegram chat id, or WhatsApp phone number.")
    parser.add_argument("--text", default="KEMET live check", help="Message text.")
    parser.add_argument(
        "--template-name",
        help=(
            "Send an approved WhatsApp template instead of text, for example "
            "hello_world. Meta only allows a template as the first message to "
            "a number that has not written to you."
        ),
    )
    parser.add_argument(
        "--template-lang",
        default="en_US",
        help="Template language code, default en_US.",
    )
    parser.add_argument(
        "--template-components",
        help="Optional JSON array of template components.",
    )
    parser.add_argument(
        "--credential-ref",
        help="Credential reference, default env://KEMET_SECRET_<PROVIDER>_PRIMARY.",
    )
    parser.add_argument(
        "--phone-number-id",
        help="WhatsApp phone number id, when the credential JSON omits it.",
    )
    parser.add_argument(
        "--api-version",
        help="WhatsApp Graph API version, for example v24.0.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate the configuration only; send nothing.",
    )
    args = parser.parse_args()

    reference = args.credential_ref or DEFAULT_REFS[args.provider]
    report = {"provider": args.provider, "credential_ref": reference}

    try:
        credential = await resolve_credential(reference)
    except SecretResolutionError as exc:
        report.update(
            {
                "ok": False,
                "stage": "credential",
                "error": str(exc),
                "hint": (
                    "Set the variable named in the reference before running "
                    "this command. For WhatsApp the value is a JSON object "
                    "with access_token and phone_number_id."
                ),
            }
        )
        print(json.dumps(report, indent=2))
        return 2

    try:
        adapter = build_adapter(args.provider, credential, args)
    except ValueError as exc:
        report.update(
            {
                "ok": False,
                "stage": "credential-format",
                "error": str(exc),
            }
        )
        print(json.dumps(report, indent=2))
        return 2

    report["credential_ok"] = True

    if args.provider == "whatsapp":
        report["phone_number_id"] = adapter.phone_number_id
        report["api_version"] = adapter.api_version

    if args.check:
        report.update({"ok": True, "stage": "check", "sent": False})
        print(json.dumps(report, indent=2))
        return 0

    if not args.to:
        report.update(
            {
                "ok": False,
                "stage": "arguments",
                "error": "--to is required to send a message.",
            }
        )
        print(json.dumps(report, indent=2))
        return 2

    report["to"] = args.to

    if args.template_name and args.provider != "whatsapp":
        report.update(
            {
                "ok": False,
                "stage": "arguments",
                "error": "Templates are supported for WhatsApp only.",
            }
        )
        print(json.dumps(report, indent=2))
        return 2

    try:
        if args.template_name:
            template = {
                "name": args.template_name,
                "language": {"code": args.template_lang},
            }

            if args.template_components:
                template["components"] = json.loads(args.template_components)

            report["template"] = template
            response = await adapter.send_template(
                recipient_id=args.to,
                template=template,
            )
        else:
            report["text"] = args.text
            response = await adapter.send_text(
                recipient_id=args.to,
                text=args.text,
            )
    except (TelegramAPIError, WhatsAppAPIError) as exc:
        message = str(exc)
        status_code = getattr(exc, "status_code", None)
        report.update(
            {
                "ok": False,
                "stage": "send",
                "error": message,
                "status_code": status_code,
                "retryable": getattr(exc, "retryable", False),
                "hint": hint_for(args.provider, status_code, message),
            }
        )
        provider_error = getattr(exc, "provider_error", None)
        if provider_error:
            report["provider_error"] = provider_error
        print(json.dumps(report, indent=2))
        return 1
    finally:
        close = getattr(adapter, "close", None)
        if close is not None:
            await close()

    report.update(
        {
            "ok": True,
            "stage": "sent",
            "provider_message_id": response.get("provider_message_id"),
            "response": response,
        }
    )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
