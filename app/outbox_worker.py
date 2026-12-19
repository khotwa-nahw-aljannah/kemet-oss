from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.outbox_repository import OutboxRepository

logger = logging.getLogger(__name__)

# One retry, only for an error the adapter marks retryable, and only after a
# pause long enough for a rate limit or a blip to clear.
RETRY_DELAY_SECONDS = 0.5

# The delivery loop runs inside the web process, so it may not sleep for as
# long as a provider asks. Above this the row is requeued instead of slept.
MAX_RETRY_SLEEP_SECONDS = 60.0

# How many times one row may be parked before it is failed instead. A
# provider that keeps asking us to wait is not making progress, and a row
# with no ceiling parks for ever where nobody sees it.
MAX_DEFERRALS = 20


class DeliveryUncertain(Exception):
    pass


from app import timing
from app.adapters.errors import ProviderError
from app.adapters.vault import SecretResolutionError

class DeliveryRejected(Exception):
    pass


class DeliveryNeedsPermission(DeliveryRejected):
    """الرسالة محتاجة تذكرة صلاحية — مش فشل نهائي، وممكن ترجع بعد الموافقة.

    الرفض العادي بيسجّل failed ويخلص؛ ده بيسيب الرسالة draft/pending عشان
    موافقة صاحب الحساب ترجّعها للطابور. (١٩ ديسمبر ٢٠٢٦.)
    """



class DeliveryDeferred(Exception):
    """The provider asked for a longer wait than the loop may sleep.

    The row is parked with that wait recorded, not failed: nothing was sent,
    and the next pass after the wait claims it again.
    """

    def __init__(self, retry_after: float):
        super().__init__(f"provider asked for {retry_after:g}s")
        self.retry_after = retry_after


def digest_payload(payload: Any) -> str:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


# Message kinds that are free-form (not a pre-approved template), so the
# WhatsApp 24-hour service window applies to them.
MEDIA_KINDS = ("image", "document", "audio", "voice")
FREE_FORM_KINDS = ("text",) + MEDIA_KINDS


# The opening of the line that says the search is still running. It is kept
# here as a literal so the worker does not import the search stack, and a test
# asserts it is the opening of web_search.STILL_SEARCHING so the two cannot
# drift apart.
HOLDING_LINE_PREFIX = "\u0644\u0633\u0647 \u0628\u062f\u0648\u0631"


async def _send_text_or_edit(
    adapter: Any,
    *,
    recipient_id: str,
    text: str,
    placeholder_message_id: str | None,
) -> dict[str, Any]:
    """
    Send the text, or edit the holding line that is already on screen.

    The visible wait depends on this one decision: when a turn already put a
    message in the chat and this is the answer for the same turn on Telegram,
    the answer replaces that message. WhatsApp has no edit, so it always
    sends, which is the one line then the final.
    """
    if placeholder_message_id and hasattr(adapter, "edit_text"):
        return await adapter.edit_text(
            recipient_id=recipient_id,
            message_id=placeholder_message_id,
            text=text,
        )

    return await adapter.send_text(recipient_id=recipient_id, text=text)


class OutboxWorker:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        adapter_factory: Any,
        secret_resolver: Any,
        worker_id: str | None = None,
        whatsapp_status_client: Any = None,
        telegram_status_client: Any = None,
    ):
        self.session_factory = session_factory
        self.adapter_factory = adapter_factory
        self.secret_resolver = secret_resolver
        self.worker_id = worker_id or str(uuid4())
        # Optional: without a status client for a provider, its uncertain
        # messages are left alone rather than guessed at.
        self.whatsapp_status_client = whatsapp_status_client
        self.telegram_status_client = telegram_status_client

    async def _send_media(
        self,
        adapter: Any,
        *,
        message: dict[str, Any],
        recipient_id: str,
    ) -> dict[str, Any]:
        """
        Load the approved file and hand it to the adapter. A missing or
        changed file is a definite "not sent" (nothing reached the provider).
        """
        from app.config import settings as app_settings
        from app.media import MediaError, MediaStore

        payload = message["payload"]
        try:
            async with self.session_factory() as session:
                record, data = await MediaStore(
                    session, data_dir=app_settings.data_dir
                ).read(
                    owner_id=message["owner_id"],
                    media_id=UUID(str(payload.get("media_id"))),
                    expected_sha256=payload.get("sha256"),
                )
        except (MediaError, ValueError) as exc:
            raise DeliveryRejected(f"Attachment unusable: {exc}") from exc

        return await adapter.send_media(
            recipient_id=recipient_id,
            kind=message["message_kind"],
            data=data,
            filename=record["filename"],
            mime_type=record["mime_type"],
            caption=payload.get("caption"),
        )

    async def _claim_one(self) -> dict[str, Any] | None:
        async with self.session_factory() as session:
            async with session.begin():
                lock_result = await session.execute(
                    text("""
                        SELECT locked
                        FROM kemet_delivery_kill_switch
                        WHERE id = 1
                        FOR UPDATE
                    """)
                )
                lock = lock_result.first()
                if lock is None or lock[0]:
                    return None

                result = await session.execute(
                    text("""
                        SELECT o.*
                        FROM kemet_connector_outbox o
                        WHERE o.status IN ('approved', 'queued')
                          AND o.delivery_outcome = 'pending'
                          AND o.approval_hash = o.payload_digest
                          AND (
                              o.next_attempt_at IS NULL
                              OR o.next_attempt_at <= now()
                          )
                          AND (
                              o.claimed_at IS NULL
                              OR o.claimed_at < now() - interval '3 minutes'
                          )
                          AND NOT EXISTS (
                              SELECT 1
                              FROM kemet_delivery_events e
                              WHERE e.outbox_id = o.id
                                AND e.event_type IN (
                                    'sent',
                                    'delivered',
                                    'read',
                                    'failed',
                                    'uncertain',
                                    'manual_review'
                                )
                          )
                        ORDER BY o.created_at, o.id
                        FOR UPDATE SKIP LOCKED
                        LIMIT 1
                    """)
                )
                row = result.mappings().first()
                if row is None:
                    return None

                claim_token = str(uuid4())
                claimed = await session.execute(
                    text("""
                        UPDATE kemet_connector_outbox
                        SET status = 'sending',
                            claim_token = :claim_token,
                            claimed_at = now(),
                            attempt_count = attempt_count + 1,
                            updated_at = now()
                        WHERE id = :outbox_id
                          AND delivery_outcome = 'pending'
                        RETURNING *
                    """),
                    {
                        "claim_token": claim_token,
                        "outbox_id": row["id"],
                    },
                )
                claimed_row = claimed.mappings().first()
                return dict(claimed_row) if claimed_row else None

    async def _release_as_uncertain(
        self,
        message: dict[str, Any],
        reason: str,
    ) -> None:
        async with self.session_factory() as session:
            async with session.begin():
                repo = OutboxRepository(session)
                await repo.mark_uncertain(
                    outbox_id=message["id"],
                    provider=message["provider"],
                    reason=reason,
                )

    async def _park_for_permission(
        self, message: dict[str, Any], note: str
    ) -> None:
        """ترجع الرسالة مسودة معلّقة بدل ما تتسجّل فشل نهائي.

        الموافقة بعد كده بترجّعها approved، والطابور بيبعتها في أول دورة.
        """
        try:
            async with self.session_factory() as session:
                await session.execute(
                    text(
                        """
                        UPDATE kemet_connector_outbox
                        SET status = 'draft',
                            delivery_outcome = 'pending',
                            last_delivery_error_code = 'NeedsPermission',
                            last_error = :note,
                            outcome_recorded_at = NULL,
                            claim_token = NULL,
                            claimed_at = NULL,
                            updated_at = now()
                        WHERE id = :outbox_id
                        """
                    ),
                    {"note": str(note)[:200], "outbox_id": message["id"]},
                )
                await session.commit()
        except Exception:
            logger.exception("تعذّر تركين الرسالة على سؤال الصلاحية")

    async def _record_result(
        self,
        message: dict[str, Any],
        *,
        outcome: str,
        provider_message_id: str | None = None,
        error_code: str | None = None,
        provider_response: dict[str, Any] | None = None,
    ) -> bool:
        async with self.session_factory() as session:
            async with session.begin():
                repo = OutboxRepository(session)
                result = await session.execute(
                    text("""
                        UPDATE kemet_connector_outbox
                        SET status = :status,
                            delivery_outcome = :outcome,
                            provider_message_id = COALESCE(
                                :provider_message_id,
                                provider_message_id
                            ),
                            last_delivery_error_code = :error_code,
                            outcome_recorded_at = now(),
                            claim_token = NULL,
                            claimed_at = NULL,
                            updated_at = now()
                        WHERE id = :outbox_id
                          AND claim_token = :claim_token
                    """),
                    {
                        "status": outcome,
                        "outcome": outcome,
                        "provider_message_id": provider_message_id,
                        "error_code": error_code,
                        "outbox_id": message["id"],
                        "claim_token": message["claim_token"],
                    },
                )
                if result.rowcount != 1:
                    logger.warning(
                        "Outbox %s result not recorded: claim_token no longer matches.",
                        message["id"],
                    )
                    return False
                # One line per send, so the per-surface message ids of a turn
                # can be read straight out of the deployment logs.
                logger.info(
                    "outbox sent id=%s provider=%s recipient=%s outcome=%s"
                    " provider_message_id=%s turn=%s",
                    message["id"],
                    message.get("provider"),
                    message.get("recipient_id"),
                    outcome,
                    provider_message_id,
                    message.get("turn_id"),
                )
                await repo.record_event(
                    outbox_id=message["id"],
                    provider=message["provider"],
                    event_type=outcome,
                    provider_message_id=provider_message_id,
                    event_payload=provider_response or {
                        "error_code": error_code
                    },
                )
        return True

    async def recover_stale_sending(
        self,
        older_than_seconds: int,
    ) -> int:
        older_than_seconds = max(1, older_than_seconds)

        async with self.session_factory() as session:
            async with session.begin():
                repo = OutboxRepository(session)

                result = await session.execute(
                    text("""
                        UPDATE public.kemet_connector_outbox
                        SET status = 'uncertain',
                            delivery_outcome = 'uncertain',
                            last_delivery_error_code = 'StaleSendingRecovery',
                            outcome_recorded_at = now(),
                            claim_token = NULL,
                            claimed_at = NULL,
                            updated_at = now()
                        WHERE status = 'sending'
                          AND claimed_at < now()
                              - (:older_than_seconds * INTERVAL '1 second')
                        RETURNING id, provider, provider_message_id
                    """),
                    {"older_than_seconds": older_than_seconds},
                )

                rows = result.mappings().all()

                for row in rows:
                    await repo.record_event(
                        outbox_id=row["id"],
                        provider=row["provider"],
                        event_type="uncertain",
                        provider_message_id=row["provider_message_id"],
                        event_payload={
                            "reason": "Sending lease expired; delivery outcome unknown.",
                            "code": "StaleSendingRecovery",
                        },
                    )

                return len(rows)

    async def _turn_placeholder(
        self, message: dict[str, Any]
    ) -> str | None:
        """
        The message id of a line this same turn already put in this chat.

        Only Telegram can replace a message, so this returns None for every
        other provider, and None when the turn has not sent anything yet.
        """
        if message.get("provider") != "telegram":
            return None

        key = str(message.get("idempotency_key") or "")

        # The answer to a search that outlived the reply is not part of the
        # original turn: continue_search creates its draft without a turn id.
        # The holding line is still standing in the chat, so the answer
        # replaces it by matching the line itself. HOLDING_LINE_PREFIX has to
        # stay the opening of web_search.STILL_SEARCHING; a test asserts it.
        if key.startswith("search-followup:"):
            return await self._standing_holding_line(message)

        if not message.get("turn_id"):
            return None

        async with self.session_factory() as session:
            result = await session.execute(
                text("""
                    SELECT provider_message_id
                    FROM public.kemet_connector_outbox
                    WHERE turn_id = :turn_id
                      AND provider = 'telegram'
                      AND message_kind = 'text'
                      AND status = 'sent'
                      AND provider_message_id IS NOT NULL
                      AND id <> :outbox_id
                    ORDER BY created_at DESC
                    LIMIT 1
                """),
                {
                    "turn_id": message["turn_id"],
                    "outbox_id": message["id"],
                },
            )
            row = result.first()

        return str(row[0]) if row is not None else None

    async def _standing_holding_line(
        self, message: dict[str, Any]
    ) -> str | None:
        """The holding line still standing in this chat, if there is one."""
        async with self.session_factory() as session:
            result = await session.execute(
                text("""
                    SELECT provider_message_id
                    FROM public.kemet_connector_outbox
                    WHERE recipient_id = :recipient_id
                      AND provider = 'telegram'
                      AND message_kind = 'text'
                      AND status = 'sent'
                      AND provider_message_id IS NOT NULL
                      AND payload->>'text' LIKE :prefix
                    ORDER BY created_at DESC
                    LIMIT 1
                """),
                {
                    "recipient_id": message["recipient_id"],
                    "prefix": HOLDING_LINE_PREFIX + "%",
                },
            )
            row = result.first()

        return str(row[0]) if row is not None else None

    async def _require_permission_ticket(
        self, message: dict[str, Any], provider_recipient_id: str
    ) -> None:
        """الإرسال لحد تاني غير شات صاحب الحساب لازم تذكرة من بوابة الصلاحيات.

        شات صاحب الحساب نفسه (KEMET_AUTO_REPLY_CHAT_ID) مستثنى: الرد عليه هو
        المحادثة نفسها، ولو اتقفلت مش هيبقى فيه طريقة يوافق أصلاً.
        دلوقتي على تيليجرام بس. (طلب صاحب الحساب، ١٩ ديسمبر ٢٠٢٦)
        """
        if str(message.get("provider") or "") != "telegram":
            return
        from app.config import settings as app_settings

        own_chat = str(getattr(app_settings, "auto_reply_chat_id", "") or "").strip()
        if own_chat and str(provider_recipient_id) == own_chat:
            return
        if not own_chat:
            logger.warning(
                "KEMET_AUTO_REPLY_CHAT_ID مش متظبط: كل إرسال تيليجرام محتاج تذكرة"
            )

        from app import tool_permissions as tp

        args = {
            "recipient_id": str(message.get("recipient_id") or ""),
            "payload_digest": str(message.get("payload_digest") or ""),
        }
        try:
            async with self.session_factory() as gate_session:
                verdict = await tp.ToolPermissions(gate_session).gate(
                    owner_id=str(message.get("owner_id") or ""),
                    tool_name="telegram.send",
                    args=args,
                )
        except Exception as exc:
            logger.warning("permission gate failed: %s: %s",
                           type(exc).__name__, exc)
            raise DeliveryRejected(
                "بوابة الصلاحيات مش متاحة، فالإرسال لحد تاني مرفوض"
            ) from exc

        if verdict.get("verdict") != tp.RUN:
            await self._tell_owner_about_ask(
                owner_id=message.get("owner_id"),
                own_chat=own_chat,
                ask_id=verdict.get("ask_id"),
            )
            raise DeliveryNeedsPermission(
                "محتاج تذكرة: الإرسال لحد تاني لازم موافقة صاحب الحساب"
            )

    async def _tell_owner_about_ask(self, *, owner_id, own_chat, ask_id) -> None:
        """سؤال الموافقة بيروح شات صاحب الحساب نفسه، وده مستثنى من البوابة.

        من غير كده الرفض بيقف على لوحده ومحدش يعرف إن فيه حاجة مستنية.
        (١٩ ديسمبر ٢٠٢٦)
        """
        if not own_chat or ask_id is None or owner_id is None:
            return
        try:
            from app.outbox_repository import OutboxRepository

            text_body = (
                "فيه محاولة إرسال لحد تاني محتاجة موافقتك.\n"
                f"رقم السؤال: {ask_id}\n"
                f"مرة واحدة: /allow {ask_id}\n"
                f"دائم لنفس المستلم ونفس الرسالة: /always {ask_id}\n"
                f"رفض: /deny {ask_id}"
            )
            async with self.session_factory() as session:
                row = (
                    await session.execute(
                        text(
                            "SELECT connector_account_id, id AS recipient_id "
                            "FROM public.kemet_trusted_recipients "
                            "WHERE owner_id = :o AND provider = 'telegram' "
                            "AND provider_recipient_id = :c AND revoked_at IS NULL "
                            "LIMIT 1"
                        ),
                        {"o": owner_id, "c": own_chat},
                    )
                ).mappings().first()
                if row is None:
                    logger.warning("مفيش مستلم مسجّل لشات صاحب الحساب")
                    return
                repository = OutboxRepository(session)
                draft = await repository.create_draft(
                    owner_id=owner_id,
                    connector_account_id=row["connector_account_id"],
                    recipient_id=row["recipient_id"],
                    provider="telegram",
                    message_kind="text",
                    payload={"text": text_body},
                    idempotency_key=f"perm-ask:{ask_id}",
                )
                outbox_id = draft["id"] if isinstance(draft, dict) else draft.id
                digest = (
                    draft["payload_digest"]
                    if isinstance(draft, dict)
                    else draft.payload_digest
                )
                await repository.approve(
                    owner_id=owner_id,
                    outbox_id=outbox_id,
                    expected_payload_digest=digest,
                )
                await session.commit()
        except Exception:
            logger.exception("تعذّر تبليغ صاحب الحساب بسؤال الصلاحية")

    async def _send_once(
        self,
        message: dict[str, Any],
        *,
        adapter: Any,
        provider: str,
        provider_recipient_id: str,
        payload: dict[str, Any],
    ) -> Any:
        """One attempt at the provider, with no retry logic of its own."""
        await self._require_permission_ticket(message, provider_recipient_id)

        if message["message_kind"] == "text":
            placeholder = await self._turn_placeholder(message)
            return await _send_text_or_edit(
                adapter,
                recipient_id=provider_recipient_id,
                text=payload["text"],
                placeholder_message_id=placeholder,
            )

        if message["message_kind"] in MEDIA_KINDS:
            return await self._send_media(
                adapter,
                message=message,
                recipient_id=provider_recipient_id,
            )

        if message["message_kind"] == "template":
            if provider != "whatsapp":
                raise DeliveryRejected(
                    "Templates are supported only for WhatsApp."
                )
            return await adapter.send_template(
                recipient_id=provider_recipient_id,
                template=payload,
            )

        raise DeliveryRejected("Unsupported message kind.")

    async def _send(self, message: dict[str, Any]) -> None:
        async with self.session_factory() as session:
            async with session.begin():
                repo = OutboxRepository(session)
                await repo.assert_delivery_unlocked()

                result = await session.execute(
                    text("""
                        SELECT
                            a.id AS account_id,
                            a.owner_id,
                            a.provider,
                            a.status AS account_status,
                            a.credential_ref,
                            r.id AS recipient_id,
                            r.provider_recipient_id,
                            r.revoked_at,
                            r.verified_at,
                            r.whatsapp_opt_in_at,
                            r.whatsapp_opt_out_at,
                            r.service_window_expires_at
                        FROM kemet_connector_accounts a
                        JOIN kemet_trusted_recipients r
                          ON r.connector_account_id = a.id
                         AND r.owner_id = a.owner_id
                         AND r.provider = a.provider
                        WHERE a.id = :account_id
                          AND a.owner_id = :owner_id
                          AND a.provider = :provider
                          AND a.status = 'active'
                          AND r.id = :recipient_id
                          AND r.revoked_at IS NULL
                        FOR SHARE OF a, r
                    """),
                    {
                        "account_id": message["connector_account_id"],
                        "owner_id": message["owner_id"],
                        "provider": message["provider"],
                        "recipient_id": message["recipient_id"],
                    },
                )
                account = result.mappings().first()
                if account is None:
                    raise DeliveryRejected("Account or recipient is no longer valid.")

                if digest_payload(message["payload"]) != message["payload_digest"]:
                    raise DeliveryRejected("Payload digest mismatch.")

                if message["approval_hash"] != message["payload_digest"]:
                    raise DeliveryRejected("Approval digest mismatch.")

                # Verification is the owner confirming this address is the
                # right person. The recipient registry treats an unverified
                # recipient as unsendable, but that guard is never called on
                # this path, so the check has to happen here too.
                if account["verified_at"] is None:
                    raise DeliveryRejected(
                        "Recipient address has not been verified; "
                        "refusing to send."
                    )

                # WhatsApp eligibility. The account check above only proves
                # the recipient row exists and is not revoked; it says
                # nothing about consent or the service window, so a message
                # could go out to someone who never opted in or who already
                # opted out.
                if account["provider"] == "whatsapp":
                    opt_in = account["whatsapp_opt_in_at"]
                    opt_out = account["whatsapp_opt_out_at"]
                    window = account["service_window_expires_at"]

                    if opt_in is None:
                        raise DeliveryRejected(
                            "Recipient has no recorded WhatsApp opt-in."
                        )

                    if opt_out is not None and opt_out >= opt_in:
                        raise DeliveryRejected(
                            "Recipient withdrew WhatsApp consent."
                        )

                    if message["message_kind"] in FREE_FORM_KINDS and (
                        window is None
                        or window <= datetime.now(timezone.utc)
                    ):
                        raise DeliveryRejected(
                            "Free-form WhatsApp message outside the 24-hour "
                            "service window; an approved template is required."
                        )

                credential_ref = account["credential_ref"]
                provider_recipient_id = account["provider_recipient_id"]
                provider = account["provider"]

        try:
            credential = await self.secret_resolver.resolve(credential_ref)
            adapter = self.adapter_factory(
                provider=provider,
                credential=credential,
            )
        except (SecretResolutionError, ValueError) as exc:
            # A missing or malformed credential means the provider was never
            # contacted, so this is a definitive failure, not an unknown
            # outcome that needs manual review.
            raise DeliveryRejected(
                f"Provider credential is unusable: {exc}"
            ) from exc

        payload = message["payload"]

        attempts = 0
        first_error: str | None = None
        while True:
            attempts += 1
            try:
                response = await self._send_once(
                    message,
                    adapter=adapter,
                    provider=provider,
                    provider_recipient_id=provider_recipient_id,
                    payload=payload,
                )
                break
            except ProviderError as exc:
                # Only a 429 proves the provider did not accept the message:
                # it refused the request outright and told us when to come
                # back. A 5xx, a transport error, an unreadable accepted body
                # or a missing message id may all have been accepted, so they
                # are never resent. A duplicate reply is worse than a failure
                # he can see.
                if exc.status_code == 429 and attempts == 1:
                    wait = (
                        exc.retry_after
                        if exc.retry_after is not None
                        else RETRY_DELAY_SECONDS
                    )
                    if wait > MAX_RETRY_SLEEP_SECONDS:
                        # Sleeping this would park the loop that every other
                        # reply shares. Park this row instead.
                        logger.warning(
                            "provider asked for %.0fs, requeueing: outbox=%s"
                            " provider=%s",
                            wait,
                            message["id"],
                            provider,
                        )
                        raise DeliveryDeferred(wait) from exc
                    logger.warning(
                        "transient provider failure, retrying once: outbox=%s"
                        " provider=%s status=%s",
                        message["id"],
                        provider,
                        exc.status_code,
                    )
                    first_error = str(exc)
                    await asyncio.sleep(wait)
                    continue

                # A 4xx answer means the provider refused the request, so
                # nothing was sent and the message is definitively failed.
                # Anything else (a timeout, a provider 5xx, an unreadable
                # response) may have been accepted, so it stays uncertain.
                if exc.definitive:
                    raise DeliveryRejected(
                        f"Provider rejected the message: {exc}"
                    ) from exc

                raise DeliveryUncertain(
                    f"Provider outcome unknown: {exc}"
                ) from exc

        if not isinstance(response, dict):
            raise DeliveryUncertain("Provider response was not structured.")

        if response.get("accepted") is not True:
            raise DeliveryUncertain("Provider acceptance was not confirmed.")

        provider_message_id = response.get("provider_message_id")
        if not provider_message_id:
            raise DeliveryUncertain(
                "Provider acceptance returned without a message identifier."
            )

        recorded_response = dict(response)
        if first_error is not None:
            # The retry is recorded on the write that already happens, so a
            # first-send failure that the retry rescued is countable without
            # adding a write to the send path.
            recorded_response["retried"] = True
            recorded_response["first_error"] = first_error

        await self._record_result(
            message,
            outcome="sent",
            provider_message_id=str(provider_message_id),
            provider_response=recorded_response,
        )

        # How long the answer waited between being written and reaching the
        # provider, recorded against the turn it belongs to.
        if message.get("turn_id") and message.get("created_at"):
            async with self.session_factory() as timing_session:
                created = message["created_at"]
                if created.tzinfo is None:
                    from datetime import timezone as _tz

                    created = created.replace(tzinfo=_tz.utc)
                waited = (
                    datetime.now(timezone.utc) - created
                ).total_seconds() * 1000.0
                await timing.record(
                    timing_session,
                    "delivery_ms",
                    waited,
                    turn_id=message["turn_id"],
                )

    async def replay_unmatched_statuses(self) -> int:
        """
        Retry provider status events that arrived before we knew the provider
        message id. Without this call the stored events sit there forever:
        the webhook cannot retry them (the provider's retry is deduplicated)
        and nothing else reads them.
        """
        # Imported here: the webhook module owns the matching rules, and this
        # keeps the worker free of a module-level dependency on the HTTP layer.
        from app.whatsapp_webhook import replay_unmatched_whatsapp_events

        async with self.session_factory() as session:
            async with session.begin():
                return await replay_unmatched_whatsapp_events(session)

    async def reconcile_uncertain(self, limit: int = 5) -> int:
        """
        Ask the provider about messages that are still uncertain because we
        never learned how they ended. Nothing else does this, so without the
        pass an uncertain message stays uncertain for ever even when the
        provider already knows the answer.
        """
        if self.whatsapp_status_client is None and self.telegram_status_client is None:
            return 0

        from app.delivery_reconciliation import DeliveryReconciliation

        async with self.session_factory() as session:
            rows = await session.execute(
                text("""
                    SELECT id, provider
                    FROM kemet_connector_outbox
                    WHERE status = 'uncertain'
                      AND COALESCE(outcome_recorded_at, updated_at)
                          < now() - interval '1 minute'
                    ORDER BY outcome_recorded_at, id
                    LIMIT :limit
                """),
                {"limit": limit},
            )
            candidates = [(row["id"], row["provider"]) for row in rows.mappings()]

        settled = 0
        for outbox_id, provider in candidates:
            if provider == "whatsapp" and self.whatsapp_status_client is None:
                continue
            if provider == "telegram" and self.telegram_status_client is None:
                continue

            async with self.session_factory() as session:
                async with session.begin():
                    reconciliation = DeliveryReconciliation(
                        session,
                        telegram_status_client=self.telegram_status_client,
                        whatsapp_status_client=self.whatsapp_status_client,
                    )
                    outcome = await reconciliation.reconcile(outbox_id)

            if outcome.get("result") not in {"unknown", "manual_review"}:
                settled += 1

        return settled

    async def _defer(self, message: dict[str, Any], retry_after: float) -> None:
        """Park a row until the provider's own wait has passed.

        The row stays queued and pending: nothing was sent, so it must never
        read as a failure. The wait is recorded on the row so the next pass
        and the counter can both see it, and every parking writes a delivery
        event, because a parked row was otherwise invisible everywhere but a
        log line.

        A row that keeps getting parked is not making progress. It gets
        exactly MAX_DEFERRALS parkings: the increment itself is refused at
        the cap, so the number in the code is the number of parkings a row
        receives. The next deferral after that fails the row with the
        provider's own wait in the record, so a sustained 429 surfaces
        instead of parking one message for ever.
        """
        async with self.session_factory() as session:
            async with session.begin():
                repo = OutboxRepository(session)
                row = (
                    await session.execute(
                        text("""
                            UPDATE kemet_connector_outbox
                            SET status = 'queued',
                                claimed_at = NULL,
                                claim_token = NULL,
                                lease_until = NULL,
                                next_attempt_at = now() + make_interval(secs => :wait),
                                defer_count = COALESCE(defer_count, 0) + 1,
                                last_error = :note,
                                updated_at = now()
                            WHERE id = :outbox_id
                              AND delivery_outcome = 'pending'
                              AND COALESCE(defer_count, 0) < :cap
                            RETURNING defer_count
                        """),
                        {
                            "wait": float(retry_after),
                            "note": f"requeued: provider asked for {retry_after:g}s",
                            "outbox_id": message["id"],
                            "cap": MAX_DEFERRALS,
                        },
                    )
                ).mappings().first()

                if row is None:
                    # Two ways to get here: the row moved on, or it has
                    # already used every parking it gets. Only the second is
                    # a cap, so look before calling it one.
                    current = (
                        await session.execute(
                            text("""
                                SELECT defer_count, delivery_outcome
                                FROM kemet_connector_outbox
                                WHERE id = :outbox_id
                            """),
                            {"outbox_id": message["id"]},
                        )
                    ).mappings().first()

                    if current is None or current["delivery_outcome"] != "pending":
                        return

                    parked = int(current["defer_count"] or 0)
                    if parked < MAX_DEFERRALS:
                        # Another pass parked it first; nothing to do here.
                        return

                    await session.execute(
                        text("""
                            UPDATE kemet_connector_outbox
                            SET status = 'failed',
                                delivery_outcome = 'failed',
                                last_delivery_error_code = 'DeferralCap',
                                outcome_recorded_at = now(),
                                last_error = :note,
                                updated_at = now()
                            WHERE id = :outbox_id
                        """),
                        {
                            "note": (
                                f"parked {parked} times: the provider kept "
                                f"asking for {retry_after:g}s"
                            ),
                            "outbox_id": message["id"],
                        },
                    )
                    await repo.record_event(
                        outbox_id=message["id"],
                        provider=message["provider"],
                        event_type="failed",
                        event_payload={
                            "error_code": "DeferralCap",
                            "defer_count": parked,
                        },
                    )
                    return

                parked = int(row["defer_count"] or 0)
                await repo.record_event(
                    outbox_id=message["id"],
                    provider=message["provider"],
                    event_type="deferred",
                    event_payload={
                        "retry_after": float(retry_after),
                        "defer_count": parked,
                    },
                    event_key=f"defer-{parked}",
                )

    async def run_once(self) -> bool:
        await self.recover_stale_sending(180)
        await self.replay_unmatched_statuses()
        message = await self._claim_one()
        if message is None:
            # Nothing to send: use the idle tick to settle messages the
            # provider has already answered about. Kept off the send path so
            # the provider is only polled when the queue is quiet.
            await self.reconcile_uncertain()
            return False

        try:
            await self._send(message)
        except DeliveryDeferred as exc:
            await self._defer(message, exc.retry_after)
        except DeliveryNeedsPermission as exc:
            await self._park_for_permission(message, str(exc))
        except DeliveryRejected as exc:
            await self._record_result(
                message,
                outcome="failed",
                error_code=type(exc).__name__,
                provider_response={"reason": str(exc)},
            )
        except DeliveryUncertain as exc:
            await self._release_as_uncertain(
                message,
                f"{type(exc).__name__}: {exc}",
            )
        except Exception as exc:
            # A network exception may happen after the provider accepted the
            # message. Treat it as uncertain; never retry automatically.
            await self._release_as_uncertain(
                message,
                f"Unclassified delivery exception: {type(exc).__name__}",
            )
        return True