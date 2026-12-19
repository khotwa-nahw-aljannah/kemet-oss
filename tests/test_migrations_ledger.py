"""The ledger is the only proof of what was applied, so it cannot be partial.

A row recorded without a digest says "this ran" and nothing about which file
ran. Skipping it silently leaves the schema unproven for ever.

The test builds its own throwaway database and drops it afterwards. Corrupting
the shared ledger would be visible to every other test in the session, and a
test that changes state it does not own is a flake waiting to happen.
"""

from __future__ import annotations

import os
import uuid

import pytest

from scripts.apply_migrations import apply, plan


def _url_for(database: str) -> str:
    raw = os.environ["KEMET_TEST_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    head, _, tail = raw.partition("?")
    base = head.rsplit("/", 1)[0]
    return f"{base}/{database}?{tail}" if tail else f"{base}/{database}"


async def _admin(sql: str) -> None:
    import asyncpg

    conn = await asyncpg.connect(_url_for("postgres"))
    try:
        await conn.execute(sql)
    finally:
        await conn.close()


@pytest.mark.parametrize("attempt", [1, 2, 3])
async def test_a_ledger_row_without_a_digest_is_refused(attempt):
    scratch = f"kemet_ledger_{uuid.uuid4().hex[:10]}"
    await _admin(f'CREATE DATABASE "{scratch}"')
    url = _url_for(scratch)

    try:
        # A fresh database takes every migration, so the next run has nothing
        # to do and would otherwise be a quiet success.
        assert await apply(url, dry_run=False) == 0

        version, _path, _digest = plan()[-1]
        import asyncpg

        conn = await asyncpg.connect(url)
        try:
            await conn.execute(
                "UPDATE public.kemet_schema_migrations SET details = '{}'::jsonb"
                " WHERE version = $1",
                version,
            )
        finally:
            await conn.close()

        assert await apply(url, dry_run=False) == 1
    finally:
        await _admin(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
