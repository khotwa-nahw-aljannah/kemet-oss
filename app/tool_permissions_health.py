"""عدّادات بوابة الصلاحيات: قاعدة «الافتراضي سؤال» بتتقاس مش بتتقال.
الملف ده مابينفّذش أداة ومابيمنحش صلاحية — بيجمع أرقام بس. (١٩ ديسمبر ٢٠٢٦)
"""

import logging
from datetime import datetime

from sqlalchemy import text

from app import tool_permissions as _tp

LOG = logging.getLogger(__name__)


async def snapshot(session) -> dict:
    try:
        try:
            await _tp.ToolPermissions(session).ensure_tables()

            asks_row = (await session.execute(
                text(
                    """
                    SELECT
                        COUNT(*) AS asks,
                        COUNT(*) FILTER (WHERE decision = 'pending') AS pending,
                        COUNT(*) FILTER (WHERE decision = 'allowed_once') AS allowed_once,
                        COUNT(*) FILTER (WHERE decision = 'always') AS always,
                        COUNT(*) FILTER (WHERE decision = 'denied') AS denied,
                        COUNT(*) FILTER (WHERE destructive) AS destructive,
                        COUNT(*) FILTER (WHERE asked_at >= now() - interval '24 hours') AS last_day
                    FROM kemet_tool_asks
                    """
                )
            )).mappings().first()

            grants_row = (await session.execute(
                text(
                    """
                    SELECT
                        COUNT(*) AS grants,
                        COUNT(*) FILTER (WHERE revoked_at IS NULL) AS active,
                        COUNT(*) FILTER (WHERE revoked_at IS NOT NULL) AS revoked
                    FROM kemet_tool_grants
                    """
                )
            )).mappings().first()

            history_row = (await session.execute(
                text("SELECT COUNT(*) AS history FROM kemet_tool_permission_history")
            )).mappings().first()

            recent_rows = (await session.execute(
                text(
                    """
                    SELECT
                        tool_name,
                        destructive,
                        decision,
                        to_char(asked_at, 'YYYY-MM-DD HH24:MI:SS') AS asked_at
                    FROM kemet_tool_asks
                    ORDER BY asked_at DESC
                    LIMIT 8
                    """
                )
            )).mappings().all()

            return {
                "asks": dict(asks_row),
                "grants": dict(grants_row),
                "history": int(history_row["history"]),
                "recent": [dict(row) for row in recent_rows],
            }
        except Exception:
            try:
                await session.rollback()
            except Exception:
                LOG.exception("rollback failed in tool_permissions_health.snapshot")
            raise
    except Exception as exc:
        LOG.exception("tool_permissions_health.snapshot failed")
        return {
            "asks": {},
            "grants": {},
            "history": 0,
            "recent": [],
            "error": f"{type(exc).__name__}: {exc}",
        }
