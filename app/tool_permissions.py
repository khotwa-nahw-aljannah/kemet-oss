"""الافتراضي سؤال؛ «مرة واحدة» بتستهلك نفسها؛ «دائم» على اسم الفعل + هاش الوسائط؛ المدمّر بيسأل كل مرة وماينفعش «دائم» له؛ والتاريخ append-only."""

import hashlib
import json
import logging
from datetime import datetime

from sqlalchemy import text

RUN = "run"
ASK = "ask"
CHOICES = ("allow_once", "always", "deny")

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS kemet_tool_asks (
        id bigserial PRIMARY KEY,
        owner_id text NOT NULL,
        tool_name text NOT NULL,
        args_json jsonb NOT NULL,
        args_digest text NOT NULL,
        destructive boolean NOT NULL DEFAULT false,
        decision text NOT NULL DEFAULT 'pending',
        asked_at timestamptz NOT NULL DEFAULT now(),
        decided_at timestamptz,
        consumed_at timestamptz
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS kemet_tool_asks_owner_asked_idx
    ON kemet_tool_asks (owner_id, asked_at DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS kemet_tool_grants (
        id bigserial PRIMARY KEY,
        owner_id text NOT NULL,
        tool_name text NOT NULL,
        args_json jsonb NOT NULL,
        args_digest text NOT NULL,
        granted_at timestamptz NOT NULL DEFAULT now(),
        revoked_at timestamptz,
        from_ask bigint
    )
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS kemet_tool_grants_owner_tool_digest_uq
    ON kemet_tool_grants (owner_id, tool_name, args_digest)
    """,
    """
    CREATE TABLE IF NOT EXISTS kemet_tool_permission_history (
        id bigserial PRIMARY KEY,
        owner_id text NOT NULL,
        at timestamptz NOT NULL DEFAULT now(),
        kind text NOT NULL,
        tool_name text,
        args_json jsonb,
        detail text
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS kemet_tool_permission_history_owner_at_idx
    ON kemet_tool_permission_history (owner_id, at DESC)
    """,
)


def args_digest(tool_name: str, args: dict) -> str:
    payload = json.dumps(args, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((tool_name + "\u0000" + payload).encode("utf-8")).hexdigest()


LOG = logging.getLogger(__name__)


def _as_args(value):
    """jsonb بيرجع dict من asyncpg، والنص بيرجع نص — الاتنين مقبولين."""
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    try:
        return json.loads(value)
    except Exception:
        return None


class ToolPermissions:
    def __init__(self, session):
        self.session = session

    async def ensure_tables(self):
        try:
            for stmt in SCHEMA:
                await self.session.execute(text(stmt))
            await self.session.commit()
        except Exception:
            await self.session.rollback()

    async def _history(self, *, owner_id, kind, tool_name, args, detail=""):
        await self.session.execute(
            text(
                """
                INSERT INTO kemet_tool_permission_history
                    (owner_id, kind, tool_name, args_json, detail)
                VALUES
                    (:owner_id, :kind, :tool_name, CAST(:args_json AS jsonb), :detail)
                """
            ),
            {
                "owner_id": owner_id,
                "kind": kind,
                "tool_name": tool_name,
                "args_json": json.dumps(args, ensure_ascii=False, sort_keys=True, separators=(",", ":")) if args is not None else None,
                "detail": detail,
            },
        )

    async def _open_ask(self, *, owner_id, tool_name, args, digest, destructive):
        result = await self.session.execute(
            text(
                """
                INSERT INTO kemet_tool_asks
                    (owner_id, tool_name, args_json, args_digest, destructive)
                VALUES
                    (:owner_id, :tool_name, CAST(:args_json AS jsonb), :args_digest, :destructive)
                RETURNING id
                """
            ),
            {
                "owner_id": owner_id,
                "tool_name": tool_name,
                "args_json": json.dumps(args, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                "args_digest": digest,
                "destructive": destructive,
            },
        )
        return result.scalar_one()

    async def gate(self, *, owner_id, tool_name, args, destructive=False) -> dict:
        try:
            digest = args_digest(tool_name, args)
            if destructive:
                ask_id = await self._open_ask(
                    owner_id=owner_id,
                    tool_name=tool_name,
                    args=args,
                    digest=digest,
                    destructive=True,
                )
                await self._history(
                    owner_id=owner_id,
                    kind="asked",
                    tool_name=tool_name,
                    args=args,
                    detail="destructive",
                )
                await self.session.commit()
                return {"verdict": ASK, "ask_id": ask_id, "reason": "destructive"}

            # قسيمة «مرة واحدة» اتقررت ولسه مااتستهلكتش: تذكرة صالحة لاستخدام
            # واحد. بتتستهلك هنا عند أول استخدام. (١٩ ديسمبر ٢٠٢٦.)
            ticket = (
                await self.session.execute(
                    text(
                        """
                        SELECT id FROM kemet_tool_asks
                        WHERE owner_id = :owner_id
                          AND tool_name = :tool_name
                          AND args_digest = :args_digest
                          AND decision = 'allowed_once'
                          AND consumed_at IS NULL
                        ORDER BY asked_at DESC
                        LIMIT 1
                        """
                    ),
                    {"owner_id": owner_id, "tool_name": tool_name,
                     "args_digest": digest},
                )
            ).first()
            if ticket is not None:
                await self.session.execute(
                    text(
                        "UPDATE kemet_tool_asks SET consumed_at = now() "
                        "WHERE id = :ask_id AND consumed_at IS NULL"
                    ),
                    {"ask_id": ticket[0]},
                )
                await self._history(owner_id=owner_id, kind="used_once",
                                    tool_name=tool_name, args=args,
                                    detail="allow_once consumed")
                await self.session.commit()
                return {"verdict": RUN, "ask_id": ticket[0],
                        "reason": "allowed once"}

            result = await self.session.execute(
                text(
                    """
                    SELECT id
                    FROM kemet_tool_grants
                    WHERE owner_id = :owner_id
                      AND tool_name = :tool_name
                      AND args_digest = :args_digest
                      AND revoked_at IS NULL
                    ORDER BY id DESC
                    LIMIT 1
                    """
                ),
                {
                    "owner_id": owner_id,
                    "tool_name": tool_name,
                    "args_digest": digest,
                },
            )
            grant_id = result.scalar_one_or_none()
            if grant_id is not None:
                await self._history(
                    owner_id=owner_id,
                    kind="granted",
                    tool_name=tool_name,
                    args=args,
                    detail="live grant",
                )
                await self.session.commit()
                return {"verdict": RUN, "grant_id": grant_id, "reason": "granted"}

            ask_id = await self._open_ask(
                owner_id=owner_id,
                tool_name=tool_name,
                args=args,
                digest=digest,
                destructive=False,
            )
            await self._history(
                owner_id=owner_id,
                kind="asked",
                tool_name=tool_name,
                args=args,
                detail="not granted",
            )
            await self.session.commit()
            return {"verdict": ASK, "ask_id": ask_id, "reason": "not granted"}
        except Exception as exc:
            await self.session.rollback()
            return {"verdict": ASK, "ask_id": None, "reason": f"gate failed: {type(exc).__name__}"}

    async def decide(self, *, ask_id, choice) -> dict:
        try:
            if choice not in CHOICES:
                raise ValueError(f"unknown choice: {choice}")

            ask_row = await self.session.execute(
                text(
                    """
                    SELECT id, owner_id, tool_name, args_json, args_digest, destructive, decision
                    FROM kemet_tool_asks
                    WHERE id = :ask_id
                    """
                ),
                {"ask_id": ask_id},
            )
            ask = ask_row.mappings().first()
            if ask is None:
                raise ValueError("unknown ask")
            if ask["decision"] != "pending":
                raise ValueError("ask already decided")
            if choice == "always" and ask["destructive"]:
                raise ValueError("الأفعال المدمّرة بتتأكد كل مرة، ومفيش إذن دائم لها")

            if choice == "deny":
                await self.session.execute(
                    text(
                        """
                        UPDATE kemet_tool_asks
                        SET decision = 'denied', decided_at = now()
                        WHERE id = :ask_id AND decision = 'pending'
                        """
                    ),
                    {"ask_id": ask_id},
                )
                await self._history(
                    owner_id=ask["owner_id"],
                    kind="denied",
                    tool_name=ask["tool_name"],
                    args=_as_args(ask["args_json"]),
                    detail="denied",
                )
                await self.session.commit()
                return {"verdict": "denied"}

            if choice == "always":
                grant_result = await self.session.execute(
                    text(
                        """
                        INSERT INTO kemet_tool_grants
                            (owner_id, tool_name, args_json, args_digest, from_ask)
                        VALUES
                            (:owner_id, :tool_name, CAST(:args_json AS jsonb), :args_digest, :from_ask)
                        ON CONFLICT (owner_id, tool_name, args_digest)
                        DO UPDATE SET revoked_at = NULL
                        RETURNING id
                        """
                    ),
                    {
                        "owner_id": ask["owner_id"],
                        "tool_name": ask["tool_name"],
                        "args_json": (ask["args_json"]
                                      if isinstance(ask["args_json"], str)
                                      else json.dumps(_as_args(ask["args_json"]),
                                                      ensure_ascii=False)),
                        "args_digest": ask["args_digest"],
                        "from_ask": ask_id,
                    },
                )
                grant_id = grant_result.scalar_one()
                await self.session.execute(
                    text(
                        """
                        UPDATE kemet_tool_asks
                        SET decision = 'always', decided_at = now()
                        WHERE id = :ask_id AND decision = 'pending'
                        """
                    ),
                    {"ask_id": ask_id},
                )
                await self._history(
                    owner_id=ask["owner_id"],
                    kind="granted",
                    tool_name=ask["tool_name"],
                    args=_as_args(ask["args_json"]),
                    detail="always",
                )
                await self.session.commit()
                return {"verdict": RUN, "grant_id": grant_id}

            await self.session.execute(
                text(
                    """
                    UPDATE kemet_tool_asks
                    SET decision = 'allowed_once', decided_at = now()
                    WHERE id = :ask_id AND decision = 'pending'
                    """
                ),
                {"ask_id": ask_id},
            )
            await self._history(
                owner_id=ask["owner_id"],
                kind="allowed_once",
                tool_name=ask["tool_name"],
                args=_as_args(ask["args_json"]),
                detail="allow_once",
            )
            await self.session.commit()
            return {"verdict": RUN}
        except ValueError:
            # رفض مقصود (إذن دائم لفعل مدمّر) — بيوصل للمتصل، مش بيتحوّل لسؤال
            await self.session.rollback()
            raise
        except Exception as exc:
            await self.session.rollback()
            LOG.exception("بوابة الصلاحيات: القرار فشل")
            return {"verdict": ASK, "ask_id": None,
                    "reason": f"decide failed: {type(exc).__name__}: {exc}"}

    async def revoke(self, *, owner_id, grant_id) -> bool:
        try:
            result = await self.session.execute(
                text(
                    """
                    UPDATE kemet_tool_grants
                    SET revoked_at = now()
                    WHERE id = :grant_id AND owner_id = :owner_id AND revoked_at IS NULL
                    RETURNING id
                    """
                ),
                {"grant_id": grant_id, "owner_id": owner_id},
            )
            changed_id = result.scalar_one_or_none()
            if changed_id is None:
                await self.session.commit()
                return False
            await self._history(
                owner_id=owner_id,
                kind="revoked",
                tool_name=None,
                args=None,
                detail=f"grant {grant_id}",
            )
            await self.session.commit()
            return True
        except Exception:
            await self.session.rollback()
            return False

    async def grants(self, *, owner_id, limit=20) -> list[dict]:
        try:
            result = await self.session.execute(
                text(
                    """
                    SELECT id, tool_name, args_json, args_digest, granted_at, revoked_at, from_ask
                    FROM kemet_tool_grants
                    WHERE owner_id = :owner_id AND revoked_at IS NULL
                    ORDER BY granted_at DESC
                    LIMIT :limit
                    """
                ),
                {"owner_id": owner_id, "limit": limit},
            )
            return [dict(row) for row in result.mappings().all()]
        except Exception:
            await self.session.rollback()
            return []

    async def pending(self, *, owner_id, limit=20) -> list[dict]:
        try:
            result = await self.session.execute(
                text(
                    """
                    SELECT id, tool_name, args_json, args_digest, destructive, asked_at
                    FROM kemet_tool_asks
                    WHERE owner_id = :owner_id AND decision = 'pending'
                    ORDER BY asked_at DESC
                    LIMIT :limit
                    """
                ),
                {"owner_id": owner_id, "limit": limit},
            )
            return [dict(row) for row in result.mappings().all()]
        except Exception:
            await self.session.rollback()
            return []

    async def history(self, *, owner_id, limit=20) -> list[dict]:
        try:
            result = await self.session.execute(
                text(
                    """
                    SELECT id, at, kind, tool_name, args_json, detail
                    FROM kemet_tool_permission_history
                    WHERE owner_id = :owner_id
                    ORDER BY at DESC
                    LIMIT :limit
                    """
                ),
                {"owner_id": owner_id, "limit": limit},
            )
            return [dict(row) for row in result.mappings().all()]
        except Exception:
            await self.session.rollback()
            return []

    async def log(self, *, owner_id, kind, tool_name, args, detail="") -> None:
        try:
            await self._history(
                owner_id=owner_id,
                kind=kind,
                tool_name=tool_name,
                args=args,
                detail=detail,
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
