from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from app.adapters.errors import (
    ProviderError,
    retry_after_from_body,
    retry_after_seconds,
)


class WhatsAppAPIError(ProviderError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        retry_after: float | None = None,
        provider_error: dict[str, Any] | None = None,
    ):
        super().__init__(
            message,
            status_code=status_code,
            retryable=retryable,
            retry_after=retry_after,
        )
        self.provider_error = provider_error or {}


class WhatsAppStatusUnavailable(Exception):
    pass


StatusLookup = Callable[
    [str],
    Awaitable[dict[str, Any] | None],
]


class WhatsAppAdapter:
    GRAPH_BASE = "https://graph.facebook.com"

    def __init__(
        self,
        *,
        credential: str,
        timeout: float = 25.0,
        phone_number_id: str | None = None,
        api_version: str | None = None,
        status_lookup: StatusLookup | None = None,
        client: httpx.AsyncClient | None = None,
    ):
        self.timeout = timeout
        self._client = client
        self._status_lookup = status_lookup

        raw_credential = credential.strip()

        if not raw_credential:
            raise ValueError("WhatsApp credential is required.")

        parsed: dict[str, Any] = {}

        if raw_credential.startswith("{"):
            try:
                candidate = json.loads(raw_credential)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    "WhatsApp credential JSON is invalid."
                ) from exc

            if not isinstance(candidate, dict):
                raise ValueError(
                    "WhatsApp credential JSON must be an object."
                )

            parsed = candidate
            access_token = parsed.get("access_token")
            configured_phone_id = parsed.get("phone_number_id")
            configured_version = parsed.get("api_version")
        else:
            access_token = raw_credential
            configured_phone_id = None
            configured_version = None

        if not isinstance(access_token, str) or not access_token.strip():
            raise ValueError("WhatsApp access_token is required.")

        resolved_phone_id = phone_number_id or configured_phone_id

        if (
            not isinstance(resolved_phone_id, str)
            or not resolved_phone_id.strip()
            or not resolved_phone_id.isdigit()
        ):
            raise ValueError(
                "A numeric WhatsApp phone_number_id is required."
            )

        resolved_version = (
            api_version
            or configured_version
            or "v24.0"
        )

        if (
            not isinstance(resolved_version, str)
            or not resolved_version.startswith("v")
            or not resolved_version[1:].replace(".", "").isdigit()
        ):
            raise ValueError("Invalid WhatsApp Graph API version.")

        self.access_token = access_token.strip()
        self.phone_number_id = resolved_phone_id.strip()
        self.api_version = resolved_version

    async def _post_messages(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        # عدّاد الرسائل الصادرة + السقف الشهري: أول ١٠٠٠ رسالة مجانية وبعدها
        # بتتكلف، فالقرار بيتاخد قبل أي إرسال فعلي.
        from app.brain import whatsapp_quota

        quota = await whatsapp_quota.decision()
        if not quota["allowed"]:
            raise WhatsAppAPIError(
                "Monthly WhatsApp message cap reached.",
                retryable=False,
            )

        url = (
            f"{self.GRAPH_BASE}/{self.api_version}/"
            f"{self.phone_number_id}/messages"
        )

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=False,
        )

        try:
            response = await client.post(
                url,
                headers=headers,
                json=payload,
            )
        except httpx.TransportError as exc:
            raise WhatsAppAPIError(
                "WhatsApp request outcome is uncertain.",
                retryable=True,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code < 400:
            # الإرسال نجح فعلًا: نسجّله في العدّاد الشهري.
            await whatsapp_quota.record(kind=str(payload.get("type") or "text"))

        try:
            body = response.json()
        except ValueError as exc:
            # Only a server-side failure can be worth retrying. A 4xx with
            # an unreadable body is the provider rejecting the request.
            raise WhatsAppAPIError(
                "WhatsApp returned a non-JSON response.",
                status_code=response.status_code,
                retryable=(
                    response.status_code == 429
                    or response.status_code >= 500
                ),
            ) from exc

        if not isinstance(body, dict):
            raise WhatsAppAPIError(
                "Unexpected WhatsApp response format.",
                status_code=response.status_code,
                retryable=(
                    response.status_code == 429
                    or response.status_code >= 500
                ),
            )

        if response.status_code >= 400 or "error" in body:
            error = body.get("error")
            error_data = error if isinstance(error, dict) else {}

            # A provider 5xx, rate limit, or network failure can leave
            # the send outcome uncertain. Do not automatically retry here.
            retryable = (
                response.status_code == 429
                or response.status_code >= 500
            )

            raise WhatsAppAPIError(
                str(
                    error_data.get(
                        "message",
                        "WhatsApp rejected the message request.",
                    )
                ),
                status_code=response.status_code,
                retryable=retryable,
                retry_after=(
                    (
                        retry_after_from_body(body)
                        or retry_after_seconds(response.headers)
                    )
                    if response.status_code == 429
                    else None
                ),
                provider_error=error_data,
            )

        messages = body.get("messages")

        if not isinstance(messages, list) or not messages:
            raise WhatsAppAPIError(
                "WhatsApp accepted response has no messages array.",
                retryable=True,
            )

        first_message = messages[0]

        if not isinstance(first_message, dict):
            raise WhatsAppAPIError(
                "WhatsApp returned an invalid message record.",
                retryable=True,
            )

        message_id = first_message.get("id")

        if not isinstance(message_id, str) or not message_id:
            raise WhatsAppAPIError(
                "WhatsApp accepted response has no message ID.",
                retryable=True,
            )

        return {
            "accepted": True,
            "provider_message_id": message_id,
            "provider": "whatsapp",
            "phone_number_id": self.phone_number_id,
        }

    @staticmethod
    def _normalize_recipient(recipient_id: str) -> str:
        value = recipient_id.strip()

        if not value:
            raise ValueError("recipient_id is required.")

        # Cloud API recipient IDs are phone numbers in international
        # format without the leading plus sign.
        normalized = value.removeprefix("+")

        if not normalized.isdigit():
            raise ValueError(
                "WhatsApp recipient must be an international phone number."
            )

        return normalized

    async def send_text(
        self,
        *,
        recipient_id: str,
        text: str,
    ) -> dict[str, Any]:
        recipient = self._normalize_recipient(recipient_id)
        message_text = text.strip()

        if not message_text:
            raise ValueError("Message text is required.")

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {
                "preview_url": False,
                "body": message_text,
            },
        }

        return await self._post_messages(payload)

    async def _upload_media(
        self,
        *,
        data: bytes,
        filename: str,
        mime_type: str,
    ) -> str:
        """
        Upload the bytes and return the media id. Nothing reaches the
        recipient at this step, so any failure here is a definite "not
        sent": the error is raised with retryable False and, when the
        provider answered, its 4xx status.
        """
        url = (
            f"{self.GRAPH_BASE}/{self.api_version}/"
            f"{self.phone_number_id}/media"
        )
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=False,
        )
        try:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {self.access_token}"},
                data={"messaging_product": "whatsapp", "type": mime_type},
                files={"file": (filename, data, mime_type)},
            )
        except httpx.TransportError as exc:
            raise WhatsAppAPIError(
                "WhatsApp media upload failed before sending.",
                status_code=400,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        try:
            body = response.json()
        except ValueError:
            body = {}

        media_id = body.get("id") if isinstance(body, dict) else None
        if response.status_code >= 400 or not isinstance(media_id, str):
            error = body.get("error") if isinstance(body, dict) else None
            message = (
                error.get("message")
                if isinstance(error, dict)
                else "WhatsApp media upload was rejected."
            )
            raise WhatsAppAPIError(
                str(message),
                status_code=(
                    response.status_code
                    if 400 <= response.status_code < 500
                    else 400
                ),
            )
        return media_id

    async def fetch_media(
        self, media_id: str, *, max_bytes: int
    ) -> tuple[bytes, str | None]:
        """Download an inbound media file (two steps: lookup, then bytes).

        Raises WhatsAppAPIError on any failure and ValueError when the file
        is larger than max_bytes (checked before and while downloading).
        """
        if not media_id or not media_id.replace("-", "").isalnum():
            raise ValueError("Invalid media id.")
        headers = {"Authorization": f"Bearer {self.access_token}"}
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=self.timeout, follow_redirects=False
        )
        try:
            meta = await client.get(
                f"{self.GRAPH_BASE}/{self.api_version}/{media_id}",
                headers=headers,
            )
            info = meta.json() if meta.status_code < 400 else {}
            url = info.get("url") if isinstance(info, dict) else None
            if not isinstance(url, str) or not url.startswith("https://"):
                raise WhatsAppAPIError(
                    "WhatsApp media lookup failed.",
                    status_code=meta.status_code,
                )
            declared = info.get("file_size")
            if isinstance(declared, int) and declared > max_bytes:
                raise ValueError("Media file is too large.")
            response = await client.get(url, headers=headers)
            if response.status_code >= 400:
                raise WhatsAppAPIError(
                    "WhatsApp media download failed.",
                    status_code=response.status_code,
                )
            data = response.content
            if len(data) > max_bytes:
                raise ValueError("Media file is too large.")
            return data, info.get("mime_type")
        except httpx.TransportError as exc:
            raise WhatsAppAPIError("WhatsApp media download failed.") from exc
        finally:
            if owns_client:
                await client.aclose()

    async def send_media(
        self,
        *,
        recipient_id: str,
        kind: str,
        data: bytes,
        filename: str,
        mime_type: str,
        caption: str | None = None,
    ) -> dict[str, Any]:
        recipient = self._normalize_recipient(recipient_id)
        wa_type = {
            "image": "image",
            "document": "document",
            "audio": "audio",
            "voice": "audio",
            "video": "video",
        }.get(kind)
        if wa_type is None:
            raise ValueError(f"Unsupported media kind: {kind}")
        if not data:
            raise ValueError("Media is empty.")

        media_id = await self._upload_media(
            data=data, filename=filename, mime_type=mime_type
        )

        media_object: dict[str, Any] = {"id": media_id}
        if wa_type in {"image", "document", "video"} and caption and caption.strip():
            media_object["caption"] = caption.strip()[:1024]
        if wa_type == "document":
            media_object["filename"] = filename

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": wa_type,
            wa_type: media_object,
        }
        return await self._post_messages(payload)

    async def send_template(
        self,
        *,
        recipient_id: str,
        template: dict[str, Any],
    ) -> dict[str, Any]:
        recipient = self._normalize_recipient(recipient_id)

        if not isinstance(template, dict):
            raise ValueError("WhatsApp template must be an object.")

        name = template.get("name")
        language = template.get("language")
        components = template.get("components")

        # The outbox stores the Cloud API shape, {"code": "en_US"}. Accept a
        # plain string too, so both callers work.
        if isinstance(language, dict):
            language = language.get("code")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Approved template name is required.")

        if not isinstance(language, str) or not language.strip():
            raise ValueError("Template language code is required.")

        template_object: dict[str, Any] = {
            "name": name.strip(),
            "language": {
                "code": language.strip(),
            },
        }

        if components is not None:
            if not isinstance(components, list):
                raise ValueError("Template components must be a list.")

            template_object["components"] = components

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "template",
            "template": template_object,
        }

        return await self._post_messages(payload)

    async def get_message_status(
        self,
        *,
        provider_message_id: str,
    ) -> dict[str, Any]:
        """
        Resolve status from persisted WhatsApp webhook events.

        The callback must return a normalized status record:
          {"status": "sent|delivered|read|failed",
           "provider_message_id": "..."}.

        This method deliberately does not pretend that a generic Graph
        API GET can retrieve historical delivery status.
        """
        message_id = provider_message_id.strip()

        if not message_id:
            raise ValueError("provider_message_id is required.")

        if self._status_lookup is None:
            raise WhatsAppStatusUnavailable(
                "No persisted WhatsApp webhook status lookup is configured."
            )

        result = await self._status_lookup(message_id)

        if result is None:
            raise WhatsAppStatusUnavailable(
                "No WhatsApp status event has been recorded for this message."
            )

        if not isinstance(result, dict):
            raise WhatsAppStatusUnavailable(
                "WhatsApp status lookup returned an invalid result."
            )

        status_value = result.get("status")
        returned_id = result.get("provider_message_id")

        allowed_statuses = {
            "sent",
            "delivered",
            "read",
            "failed",
        }

        if status_value not in allowed_statuses:
            raise WhatsAppStatusUnavailable(
                "WhatsApp status lookup returned an unsupported status."
            )

        if returned_id != message_id:
            raise WhatsAppStatusUnavailable(
                "WhatsApp status lookup returned a mismatched message ID."
            )

        return {
            "status": status_value,
            "provider_message_id": message_id,
        }

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None