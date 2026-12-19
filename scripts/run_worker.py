"""Run the KEMET outbox delivery worker against the real providers.

Usage:
    python scripts/run_worker.py            # loop until Ctrl+C
    python scripts/run_worker.py --once     # one pass, then exit

Provider credentials are read from the environment through the same
resolver the rest of the application uses: a connector account row stores
a reference such as ``env://KEMET_SECRET_TELEGRAM_PRIMARY`` and this
worker reads that variable at send time. Secrets are never stored in the
database and never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.adapters.telegram import TelegramAdapter  # noqa: E402
from app.adapters.vault import secret_resolver  # noqa: E402
from app.adapters.whatsapp import WhatsAppAdapter  # noqa: E402
from sqlalchemy import text  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import SessionFactory, close_database  # noqa: E402
from app.outbox_worker import OutboxWorker  # noqa: E402
from app.briefing import fire_due_briefings  # noqa: E402
from app.search_followup import fire_due_followups  # noqa: E402
from app.reminders import fire_due_reminders  # noqa: E402
from app.rings import fire_due_rings  # noqa: E402
from app.whatsapp_status_lookup import WhatsAppStatusLookup  # noqa: E402


def build_adapter(*, provider: str, credential: str):
    if provider == "telegram":
        return TelegramAdapter(credential=credential)

    if provider == "whatsapp":
        # The WhatsApp credential is a JSON object holding the access
        # token and the phone number id; see .env.example.
        return WhatsAppAdapter(credential=credential)

    raise ValueError(f"Unsupported provider: {provider}")


from app.provider_credentials import ComposedSecretResolver  # noqa: E402


async def beat() -> None:
    """Heartbeat for the status panel. Never allowed to stop the worker."""
    try:
        async with SessionFactory() as session:
            await session.execute(
                text(
                    "INSERT INTO public.kemet_worker_heartbeat (id, beat_at) "
                    "VALUES (1, now()) ON CONFLICT (id) DO UPDATE SET beat_at = now()"
                )
            )
            await session.commit()
    except Exception:
        pass


def build_worker() -> OutboxWorker:
    return OutboxWorker(
        SessionFactory,
        adapter_factory=build_adapter,
        secret_resolver=ComposedSecretResolver(SessionFactory, settings),
        whatsapp_status_client=WhatsAppStatusLookup(SessionFactory),
    )


async def run_once(worker: OutboxWorker) -> int:
    handled = 0

    # Due reminders become approval drafts first; delivery stays below.
    try:
        fired = await fire_due_reminders(
            SessionFactory,
            own_chat=getattr(settings, "auto_reply_chat_id", "") or None,
            own_whatsapp=getattr(settings, "auto_reply_whatsapp_number", "") or None,
        )
        if fired["fired"] or fired["failed"]:
            print(json.dumps({"reminders": fired}), flush=True)
    except Exception as exc:  # a bad reminder must never stop delivery
        print(
            json.dumps(
                {"reminder_error": type(exc).__name__, "detail": str(exc)[:300]}
            ),
            flush=True,
        )

    # One review question for a student who has been quiet for a day.
    try:
        from app.study_followup import send_due as send_study_followups

        studied = await send_study_followups(SessionFactory)
        if any(studied.values()):
            print(json.dumps({"study_followups": studied}), flush=True)
    except Exception as exc:  # never stops delivery
        print(
            json.dumps(
                {
                    "study_followup_error": type(exc).__name__,
                    "detail": str(exc)[:300],
                }
            ),
            flush=True,
        )

    # A review the student asked for and then left: build it and send it once.
    try:
        from app.study_task import run_due as run_study_tasks

        built = await run_study_tasks(SessionFactory)
        if any(built.values()):
            print(json.dumps({"study_tasks": built}), flush=True)
    except Exception as exc:  # never stops delivery
        print(
            json.dumps(
                {
                    "study_task_error": type(exc).__name__,
                    "detail": str(exc)[:300],
                }
            ),
            flush=True,
        )

    # A search that was still running when the reply went out: continue it
    # and send the answer as a second message.
    try:
        continued = await fire_due_followups(SessionFactory)
        if any(continued.values()):
            print(json.dumps({"search_followups": continued}), flush=True)
    except Exception as exc:  # never stops delivery
        print(
            json.dumps(
                {
                    "search_followup_error": type(exc).__name__,
                    "detail": str(exc)[:300],
                }
            ),
            flush=True,
        )

    # The opt-in morning briefing: one approved draft per owner per day.
    try:
        sent = await fire_due_briefings(SessionFactory)
        if sent["sent"] or sent["failed"]:
            print(json.dumps({"briefing": sent}), flush=True)
    except Exception as exc:  # never stops delivery
        print(
            json.dumps(
                {"briefing_error": type(exc).__name__, "detail": str(exc)[:300]}
            ),
            flush=True,
        )

    # The opt-in initiative: at most one suggestion per owner per day, never
    # during quiet hours or a study block. Off unless KEMET_INITIATIVE is on.
    if getattr(settings, "initiative", False):
        try:
            from app.initiative_worker import build_client, fire_due_suggestions

            deliver = bool(getattr(settings, "initiative_deliver", False))
            client = build_client(settings) if deliver else None
            counts = await fire_due_suggestions(
                SessionFactory, client=client, deliver=deliver
            )
            if counts["allowed"] or counts["blocked"]:
                print(json.dumps({"initiative": counts}), flush=True)
        except Exception as exc:  # a bad suggestion must never stop delivery
            print(
                json.dumps(
                    {"initiative_error": type(exc).__name__, "detail": str(exc)[:300]}
                ),
                flush=True,
            )

    # Due rings create and approve their own repeat drafts; delivery stays
    # below with everything else.
    try:
        rings = await fire_due_rings(
            SessionFactory,
            data_dir=settings.data_dir,
            voice=settings.tts_voice,
            language=settings.tts_language,
        )
        if rings["repeated"] or rings["answered"] or rings["failed"]:
            print(json.dumps({"rings": rings}), flush=True)
    except Exception as exc:  # a bad ring must never stop delivery
        print(
            json.dumps(
                {"ring_error": type(exc).__name__, "detail": str(exc)[:300]}
            ),
            flush=True,
        )

    while await worker.run_once():
        handled += 1

        if handled >= settings.worker_batch_size:
            break

    return handled


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single pass over the queue and exit.",
    )
    parser.add_argument(
        "--max-passes",
        type=int,
        default=0,
        help="Stop after this many loop iterations (0 = never stop).",
    )
    args = parser.parse_args()

    worker = build_worker()

    if args.once:
        handled = await run_once(worker)
        print(json.dumps({"mode": "once", "messages_handled": handled}))
        await close_database()
        return 0

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop.set)

    print(
        json.dumps(
            {
                "mode": "loop",
                "poll_seconds": settings.worker_poll_seconds,
                "batch_size": settings.worker_batch_size,
            }
        ),
        flush=True,
    )

    passes = 0

    while not stop.is_set():
        await beat()
        try:
            handled = await run_once(worker)
            if handled:
                print(
                    json.dumps({"messages_handled": handled}),
                    flush=True,
                )
        except Exception as exc:  # keep the loop alive on a bad row
            print(
                json.dumps(
                    {
                        "worker_error": type(exc).__name__,
                        "detail": str(exc)[:300],
                    }
                ),
                flush=True,
            )

        passes += 1
        if args.max_passes and passes >= args.max_passes:
            break

        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(
                stop.wait(),
                timeout=settings.worker_poll_seconds,
            )

    await close_database()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
