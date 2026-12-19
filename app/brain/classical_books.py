"""كتب كلاسيكية نضيفة بدل نص الـOCR المبعتر.

الكتب دي نصوص محققة (OpenITI، CC BY-NC-SA 4.0) مش صور ممسوحة، فالجملة فيها
بتتقري والاقتباس منها ينفع. بتتحمّل مرة واحدة بالبصمة، مش كل إقلاع.
(١٩ ديسمبر ٢٠٢٦ — قرار الوالد: نص نضيف بدل توسيع الفلاتر.)
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

from sqlalchemy import text

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent.parent
BOOKS_DIR = ROOT / "data" / "classical"

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS kemet_seed_versions ("
    " name text PRIMARY KEY, version text NOT NULL,"
    " seeded_at timestamptz NOT NULL DEFAULT now())",
)


def _files() -> list[Path]:
    if not BOOKS_DIR.exists():
        return []
    return sorted(BOOKS_DIR.glob("*.json"))


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


async def _stored_version(session, name: str) -> str:
    row = (await session.execute(
        text("SELECT version FROM kemet_seed_versions WHERE name = :n"),
        {"n": name},
    )).first()
    return str(row[0]) if row else ""


async def _save_version(session, name: str, version: str) -> None:
    await session.execute(
        text("INSERT INTO kemet_seed_versions (name, version) VALUES (:n, :v) "
             "ON CONFLICT (name) DO UPDATE SET version = :v, seeded_at = now()"),
        {"n": name, "v": version},
    )
    await session.commit()


async def seed(session) -> int:
    """يحفظ كل كتاب مرة واحدة لكل بصمة، ويرجّع عدد الصفحات المحفوظة."""
    total = 0
    try:
        for statement in SCHEMA:
            await session.execute(text(statement))
        await session.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("classical books: version table not ready: %s", exc)
        await session.rollback()
        return 0

    for path in _files():
        name = "classical:" + path.stem
        version = _digest(path)
        try:
            if await _stored_version(session, name) == version:
                continue
            chunks = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("classical books: %s skipped: %s", path.name, exc)
            continue
        prefix = str(chunks[0].get("doc_id", "")).split("_")[0] + "_" if chunks else ""
        try:
            if prefix:
                await session.execute(
                    text("DELETE FROM public.kemet_documents "
                         "WHERE doc_id LIKE :p"), {"p": prefix + "%"})
                await session.commit()
            for start in range(0, len(chunks), 500):
                batch = chunks[start:start + 500]
                await session.execute(
                    text("INSERT INTO public.kemet_documents "
                         "(doc_id, page, heading, body, internal_test, source_name) "
                         "VALUES (:doc_id, :page, :heading, :body, false, :source_name)"),
                    [{"doc_id": row["doc_id"], "page": int(row["page"]),
                      "heading": row.get("heading", ""),
                      "body": row["body"],
                      "source_name": row.get("source_name", "")}
                     for row in batch],
                )
                await session.commit()
            await _save_version(session, name, version)
            total += len(chunks)
            logger.info("classical book seeded: %s pages=%s", path.name, len(chunks))
        except Exception as exc:  # noqa: BLE001
            logger.warning("classical book seed failed: %s: %s",
                           path.name, type(exc).__name__)
            await session.rollback()
    return total
