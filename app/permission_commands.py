"""أوامر صاحب الحساب على أسئلة الصلاحيات — الموافقة والرفض بيتمّوا من شاتّه هو. (١٩ ديسمبر ٢٠٢٦)"""

import json
import logging

from sqlalchemy import text

from app.tool_permissions import ASK, RUN, ToolPermissions

LOG = logging.getLogger(__name__)


def _normalise(body: str) -> str:
    return " ".join((body or "").strip().split()).lower()


def _compact_args(args_json) -> str:
    try:
        if isinstance(args_json, str):
            parsed = json.loads(args_json)
        else:
            parsed = args_json
        return json.dumps(parsed, ensure_ascii=False, separators=(",", ":"))
    except Exception:
        return str(args_json)



async def _release_blocked_message(session, ask_id: int) -> int:
    """الموافقة بترجّع الرسالة المعلّقة للطابور.

    الرسالة اللي اتوقفت على سؤال صلاحية بتفضل draft/pending؛ أول ما صاحب
    الحساب يوافق، بنعتمدها بنفس هاش الحمولة اللي في السؤال، والطابور بيبعتها
    في أول دورة. (١٩ ديسمبر ٢٠٢٦.)
    """
    row = (
        await session.execute(
            text("SELECT args_json FROM kemet_tool_asks WHERE id = :ask_id"),
            {"ask_id": ask_id},
        )
    ).mappings().first()
    if row is None:
        return 0
    args = row["args_json"]
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except Exception:
            return 0
    if not isinstance(args, dict):
        return 0
    digest = str(args.get("payload_digest") or "").strip()
    recipient = str(args.get("recipient_id") or "").strip()
    if not digest or not recipient:
        return 0
    result = await session.execute(
        text(
            """
            UPDATE kemet_connector_outbox
            SET status = 'approved',
                approval_hash = payload_digest,
                approved_at = now(),
                last_error = '',
                updated_at = now()
            WHERE status = 'draft'
              AND delivery_outcome = 'pending'
              AND payload_digest = :digest
              AND recipient_id::text = :recipient
            """
        ),
        {"digest": digest, "recipient": recipient},
    )
    await session.commit()
    return result.rowcount or 0

async def handle(session, *, owner_id, body: str) -> str | None:
    try:
        command = _normalise(body)
        if not command:
            return None

        if command == "/pending":
            perms = ToolPermissions(session)
            await perms.ensure_tables()
            rows = await perms.pending(owner_id=owner_id, limit=5)
            if not rows:
                return "مفيش أسئلة مفتوحة"
            lines = []
            for row in rows:
                lines.append(
                    f"{row.get('id')} — {row.get('tool_name')} — {_compact_args(row.get('args_json'))}"
                )
            return "\n".join(lines)

        parts = command.split()
        if len(parts) != 2:
            return None

        verb, raw_id = parts
        try:
            ask_id = int(raw_id)
        except ValueError:
            return None
        if verb in ("/allow", "/allow_once"):
            choice = "allow_once"
        elif verb == "/always":
            choice = "always"
        elif verb == "/deny":
            choice = "deny"
        else:
            return None

        perms = ToolPermissions(session)
        await perms.ensure_tables()
        try:
            await perms.decide(ask_id=ask_id, choice=choice)
        except ValueError as exc:
            return str(exc)

        if choice in ("allow_once", "always"):
            released = await _release_blocked_message(session, ask_id)
            if choice == "allow_once":
                line = f"اتنفّذت مرة واحدة للسؤال {ask_id}"
            else:
                line = f"اتسجّل إذن دائم للسؤال {ask_id}"
            if released:
                line += f"، والرسالة رجعت للطابور ({released})."
            return line
        return f"اترفض السؤال {ask_id}"
    except Exception:
        LOG.exception("permission command failed")
        try:
            await session.rollback()
        except Exception:
            LOG.exception("rollback failed")
        return "حصلت مشكلة، جرّب تاني"
