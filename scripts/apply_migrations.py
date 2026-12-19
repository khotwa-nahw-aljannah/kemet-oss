"""Apply KEMET migrations in dependency order, once each.

The migration filenames do not sort into a runnable order:

  0291_auth_identity.sql says it must run after 0297_unified_core.sql and
  before 0290_module_adapters.sql, and 0290 says it must run after 0297.
  Sorted by filename, 0290 and 0291 both run before 0297 exists, so a fresh
  install fails on the first foreign key to public.kemet_users.

This script runs them in the order below instead of trusting the filename
order, records each applied file in public.kemet_schema_migrations, and
refuses to run when the directory contains a migration it does not know
about, so a newly added file can never be silently skipped.

Usage:
    python -m scripts.apply_migrations --dry-run
    KEMET_DATABASE_URL=postgresql+asyncpg://... python -m scripts.apply_migrations
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"

# The pin lives next to what it pins, because the boot path is the path
# that matters and it only carries what the image carries. It sat under
# tests/ until the tree's own .dockerignore was read: that line drops
# tests/, so an image built the way this tree says to build one shipped
# without the pin and the runner stopped before uvicorn.
DIGESTS_FILE = MIGRATIONS_DIR / "digests.json"

# Dependency order, not filename order. Each line is the reason it sits here.
MIGRATION_ORDER = [
    # Creates the core schema every later migration references.
    "0297_unified_core.sql",
    # Needs kemet_users from 0297; must run before 0290.
    "0291_auth_identity.sql",
    # Needs kemet_users from 0297 and the identity columns from 0291.
    "0290_module_adapters.sql",
    # Task queue; needs kemet_users for its owner foreign key.
    "0292_task_queue.sql",
    # Connector accounts and outbox; needs the adapter tables from 0290.
    "0298_connectors_outbox.sql",
    # Cutover of legacy rows; runs last and also seeds the ledger.
    "0299_legacy_data_cutover.sql",
    # Single-row delivery kill switch read by the outbox worker before every
    # send; 0298 does not create it and sends fail without it.
    "0300_delivery_kill_switch.sql",
    # claimed_at column the outbox worker claims and releases messages with;
    # 0298 defines lease_owner/lease_until instead, so claiming fails without it.
    "0301_outbox_claim_column.sql",
    # Columns the connector/outbox code writes that 0298 never creates
    # (claim_token, outcome_recorded_at, event_payload, evidence, ...).
    "0302_connector_schema_gaps.sql",
    # Provider-level status/outcome values the reconciliation path records
    # (delivered, read) that 0298's checks reject.
    "0303_outbox_outcome_values.sql",
    # Drops the lease_owner/lease_until requirement that rejects every claim
    # the worker makes with claimed_at/claim_token.
    "0304_outbox_claim_model.sql",
    # The manual-review state the reconciliation path writes when the recorded
    # evidence contradicts itself; 0303's checks reject it, so that update
    # fails and the message stays uncertain with nobody told to look at it.
    "0305_outbox_manual_review_state.sql",
    "0306_webhook_provider_event_at.sql",
    "0307_inbound_messages.sql",
    # Reminders; needs kemet_users and kemet_trusted_recipients.
    "0308_reminders.sql",
    # Per-owner settings (brain endpoint, encrypted key); needs kemet_users.
    "0309_user_settings.sql",
    # Media files, media message kinds, inbound media columns.
    "0310_media.sql",
    # Rings (repeating voice alerts); needs media files and recipients.
    "0311_rings.sql",
    # Transcript of inbound voice notes.
    "0312_voice_transcripts.sql",
    # Provider credentials from the settings screen, status, pending contacts.
    "0313_connections.sql",
    # Opt-in morning briefing settings; needs kemet_users.
    "0314_briefing.sql",
    # One conversation per person: a person id on trusted recipients, the
    # turn table the dedupe index sits on, and turn_id on inbound/outbox.
    "0315_unified_channels.sql",
    # Unfinished searches: the reply says "لسه بدور" and the worker finishes
    # the search from the point it stopped.
    "0316_search_followups.sql",
    "0317_connector_cursor.sql",
    "0318_turn_timings.sql",
    # Reminder idempotency per inbound message; the reminder is created before
    # the reply draft, so a retried turn must not create it twice.
    # Runs before 0319 on purpose: in the only state it exists for - the
    # column present and duplicate rows already in the table - 0319's unique
    # index would fail and the runner stops at the first failure, so a dedupe
    # listed after it would never run. 0321 is written to stand on its own:
    # it creates the column, removes the copies, and builds the index itself.
    # 0320 has already been applied in production and is never edited again;
    # it stays exactly as the runner recorded it.
    # 0321 first: it creates the column before anything references it. 0320
    # is the version production already applied (it only deletes duplicates)
    # and it must run after the column exists. 0319 is idempotent.
    "0321_reminders_dedupe_standalone.sql",
    # Queue parking and the counter index: independent of the reminder
    # chain, so they run after it.
    "0322_outbox_next_attempt.sql",
    "0323_delivery_events_occurred_index.sql",
    # Turn statuses and the parking counter: both only widen tables that
    # already exist by then (kemet_turns from 0315, the outbox from 0298).
    "0324_turns_skipped_status.sql",
    "0325_outbox_defer_count.sql",
    "0326_claims_ledger.sql",
    "0327_claim_span_evidence_hash.sql",
    # Search candidates kept for judging the ranking; needs kemet_users from 0297.
    "0328_search_candidates.sql",
    "0320_reminders_dedupe.sql",
    "0319_reminders_source_message.sql",
    # Student memory is a standalone table with no foreign keys, so it can
    # run last whatever else lands.
    "0329_student_memory.sql",
    "0330_student_memory_misses.sql",
    "0331_study_followups.sql",
    "0332_study_tasks.sql",
    # Companion state (KEMET_COMPANION, off by default): two new tables only.
    "0333_companion_state.sql",
    "0334_initiative_state.sql",
    "0335_app_conversations.sql",
    "0336_unified_app_surface.sql",
    "0337_user_tasks.sql",
    "0338_tool_runs.sql",
    # إعادة توليد الرد: حالة "superseded" للرد القديم.
    "0339_app_message_superseded.sql",
    # إعدادات الشخص (ثيم/لغة/أسلوب) في Postgres بدل ملف على قرص الحاوية.
    "0340_person_settings_pg.sql",
    "0341_provider_usage.sql",
    "0342_usage_provenance.sql",
    "0343_user_usage.sql",
    "0344_user_tokens.sql",
    "0345_reply_attempts.sql",
    "0346_batch49.sql",
    "0347_safety_audit.sql",
    "0348_curriculum_map.sql",
    "0349_whatsapp_outbound.sql",
    "0350_tool_idempotency.sql",
    "0351_internal_docs.sql",
    "0352_pending_questions.sql",
    # ذاكرة المساعد والهوية: الجداول اللي كانت بتتعمل وقت الإقلاع بقت جزء من
    # المخطط (حقائق/ملخصات/هويات، كيانات وعلاقات، ربط القنوات الموثّق، صندوق
    # الخزنة، وطابور الجهاز). كلها CREATE IF NOT EXISTS، فآمنة على قاعدة فيها
    # الجداول بالفعل من مسار الإقلاع.
    "0353_memory_identity.sql",
    "0354_drop_heavy_trgm.sql",
    # كاش الإجابات: جدول الصفوف وجدول النظرات. وضع shadow الأول (تسجيل بس).
    "0360_answer_cache.sql",
    # إصدار البوابات نص (الكوميت) بدل رقم. (١٧ ديسمبر ٢٠٢٦.)
    "0361_cache_gate_version_text.sql",
    # مزوّد كل دور للسطر اليومي (§6).
    "0362_lookup_provider_class.sql",
    # عدّاد تكرار الكلمة محفوظ بدل حسابه بعد كل نشر.
    "0363_term_df.sql",
    "0364_app_recipient_no_connector.sql",
    "0365_reminder_app_conversation.sql",
    # Timing rows for the app chat path: its turns have no row in
    # kemet_turns, and the foreign key rejected every stage it recorded.
    "0366_timings_without_turn_fk.sql",
]

LEDGER_DDL = """
CREATE TABLE IF NOT EXISTS public.kemet_schema_migrations (
    version       TEXT PRIMARY KEY,
    applied_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    details       JSONB NOT NULL DEFAULT '{}'::jsonb
);
"""


def plan() -> list[tuple[str, Path, str]]:
    """Return [(version, path, sha256)] in order, or raise SystemExit."""
    on_disk = {p.name for p in MIGRATIONS_DIR.glob("*.sql")}
    missing = [name for name in MIGRATION_ORDER if name not in on_disk]
    unknown = sorted(on_disk - set(MIGRATION_ORDER))
    problems = []
    if missing:
        problems.append("listed in MIGRATION_ORDER but not on disk: " + ", ".join(missing))
    if unknown:
        problems.append("on disk but not in MIGRATION_ORDER: " + ", ".join(unknown))
    if problems:
        raise SystemExit("Migration set does not match the declared order.\n  " + "\n  ".join(problems))
    out = []
    for name in MIGRATION_ORDER:
        path = MIGRATIONS_DIR / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        out.append((path.stem, path, digest))
    return out


def database_url() -> str:
    url = os.environ.get("KEMET_DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("Set KEMET_DATABASE_URL (postgresql+asyncpg://user:pass@host/db).")
    return url.replace("postgresql+asyncpg://", "postgresql://", 1)


def verify_pinned(steps: list[tuple[str, Path, str]]) -> list[str]:
    """Every migration's digest against the pin, before anything is applied."""

    if not DIGESTS_FILE.exists():
        return [f"the pin file {DIGESTS_FILE} is missing"]

    pinned = json.loads(DIGESTS_FILE.read_text(encoding="utf-8"))
    on_disk = {path.name for _, path, _ in steps}
    problems: list[str] = []

    for _, path, digest in steps:
        expected = pinned.get(path.name)
        if expected is None:
            problems.append(f"{path.name} is not pinned")
        elif expected != digest:
            problems.append(
                f"{path.name} does not match its pin "
                f"(pinned {expected[:12]}, on disk {digest[:12]})"
            )

    for name in pinned:
        if name not in on_disk:
            problems.append(f"{name} is pinned but not on disk")

    return problems


async def apply(url: str, dry_run: bool) -> int:
    steps = plan()
    problems = verify_pinned(steps)
    if problems:
        print("STOP  the migrations do not match the pinned digests:")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print(f"{len(steps)} migrations in order:")
    for version, path, digest in steps:
        print(f"  {version:32s} {path.stat().st_size:>7d} bytes  sha256 {digest[:12]}")
    if dry_run:
        print("dry run: nothing executed")
        return 0

    import asyncio

    import asyncpg

    # ١٩ ديسمبر ٢٠٢٦ — انقطاع القرص: بوستجريس بيعمل recovery بعد كل ريستارت
    # وبيرفض الاتصال (`CannotConnectNowError: Consistent recovery state has not
    # been yet reached`) فالخطوة دي كانت بتموت في أول ثانية ومافيش deploy بيوصل
    # للتطبيق أصلًا. بنستنى بدل ما نموت.
    conn = None
    last: Exception | None = None
    for attempt in range(120):  # ~١٠ دقايق
        try:
            conn = await asyncpg.connect(url)
            break
        except Exception as exc:  # noqa: BLE001
            last = exc
            print(
                f"waiting for the database ({attempt + 1}/120): "
                f"{type(exc).__name__}: {exc}",
                flush=True,
            )
            await asyncio.sleep(5)
    if conn is None:
        raise SystemExit(f"database never accepted connections: {last}")
    try:
        await conn.execute(LEDGER_DDL)
        # The ledger records the digest of the file that was applied. Re-running
        # against a file that changed since then would skip it and leave the
        # database at the old schema while the code expects the new one, so the
        # digest is compared before anything is skipped.
        recorded: dict[str, str | None] = {}
        for row in await conn.fetch(
            "SELECT version, details FROM public.kemet_schema_migrations"
        ):
            details = row["details"]
            if isinstance(details, str):
                try:
                    details = json.loads(details)
                except json.JSONDecodeError:
                    details = {}
            if not isinstance(details, dict):
                details = {}
            recorded[row["version"]] = details.get("sha256")
        ran = 0
        for version, path, digest in steps:
            if version in recorded:
                stored = recorded[version]
                if not stored:
                    # A ledger row with no digest cannot be verified: the file
                    # that was applied is unknown, so skipping it would leave
                    # the schema unproven for ever. Refuse instead.
                    print(
                        f"STOP  {version} is recorded in the ledger with no "
                        f"sha256, so the file that was applied cannot be "
                        f"verified (current {digest[:12]}). Reconcile the "
                        f"ledger row before running again."
                    )
                    return 1
                if stored != digest:
                    print(
                        f"STOP  {version} was applied from a different file "
                        f"(recorded sha256 {stored[:12]}, current "
                        f"{digest[:12]}). Reconcile it before running again."
                    )
                    return 1
                print(f"skip  {version} (already applied)")
                continue
            sql = path.read_text(encoding="utf-8")
            print(f"apply {version} ...", end=" ", flush=True)
            try:
                async with conn.transaction():
                    await conn.execute(sql)
                    await conn.execute(
                        "INSERT INTO public.kemet_schema_migrations(version, details)"
                        " VALUES ($1, $2::jsonb)",
                        version,
                        json.dumps({"file": path.name, "sha256": digest}),
                    )
            except Exception as exc:  # noqa: BLE001 - report and stop
                print("FAILED")
                print(f"  {type(exc).__name__}: {exc}")
                return 1
            print("ok")
            ran += 1
        print(f"done: {ran} applied, {len(steps) - ran} already present")
        return 0
    finally:
        await conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    parser.add_argument("--url", default=None, help="database URL; defaults to KEMET_DATABASE_URL")
    args = parser.parse_args(argv)
    url = args.url or ""
    if not args.dry_run:
        url = url or database_url()
    return asyncio.run(apply(url, args.dry_run))


if __name__ == "__main__":
    sys.exit(main())
