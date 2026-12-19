from __future__ import annotations

import asyncio
from typing import Any

import httpx

from app.adapters.errors import (
    ProviderError,
    retry_after_from_body,
    retry_after_seconds,
)


def _person_only(destination: str) -> None:
    """يرفض الجروبات والقنوات: أي بوت مسموح، بس رسالة ماتروحش لجروب أو قناة."""
    if destination.startswith("-") or destination.startswith("@"):
        raise ValueError("الرسالة لا تُرسال إلى جروب أو قناة؛ الوجهة يجب أن تكون محادثة خاصة مع شخص فقط.")


class TelegramAPIError(ProviderError):
    """Telegram refused the request or could not be reached."""


class TelegramAdapter:
    API_BASE = "https://api.telegram.org"

    def __init__(
        self,
        *,
        credential: str,
        timeout: float = 20.0,
        client: httpx.AsyncClient | None = None,
    ):
        token = credential.strip()

        if not token or ":" not in token:
            raise ValueError("Invalid Telegram Bot API token.")

        self.token = token
        self.timeout = timeout
        self._client = client

    async def _request(
        self,
        method: str,
        payload: dict[str, Any],
        files: dict[str, Any] | None = None,
        *,
        allow_non_dict_result: bool = False,
    ) -> dict[str, Any]:
        url = f"{self.API_BASE}/bot{self.token}/{method}"

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=False,
        )

        try:
            if files:
                response = await client.post(url, data=payload, files=files)
            else:
                response = await client.post(url, json=payload)
        except httpx.TransportError as exc:
            raise TelegramAPIError(
                "Telegram request outcome is uncertain.",
                retryable=True,
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code >= 500:
            raise TelegramAPIError(
                "Telegram server error; delivery outcome is uncertain.",
                status_code=response.status_code,
                retryable=True,
            )

        try:
            body = response.json()
        except ValueError as exc:
            # Only a server-side failure can be worth retrying. A 4xx with
            # an unreadable body is the provider rejecting the request.
            raise TelegramAPIError(
                "Telegram returned a non-JSON response.",
                status_code=response.status_code,
                retryable=(
                    response.status_code == 429
                    or response.status_code >= 500
                ),
            ) from exc

        if not isinstance(body, dict):
            raise TelegramAPIError(
                "Unexpected Telegram response format.",
                status_code=response.status_code,
                retryable=(
                    response.status_code == 429
                    or response.status_code >= 500
                ),
            )

        if response.status_code >= 400 or body.get("ok") is not True:
            description = str(body.get("description", "Telegram rejected request"))

            # The wait lives in the body on this channel, not in a header:
            # parameters.retry_after, repeated in the description. The
            # header is only a fallback for a proxy that adds one.
            wait: float | None = None
            if response.status_code == 429:
                wait = retry_after_from_body(body)
                if wait is None:
                    wait = retry_after_seconds(response.headers)

            raise TelegramAPIError(
                description,
                status_code=response.status_code,
                retryable=response.status_code == 429,
                retry_after=wait,
            )

        result = body.get("result")

        # Some Bot API methods (setMessageReaction) answer with a bare
        # boolean instead of an object; the call still succeeded.
        if allow_non_dict_result and body.get("ok") is True:
            return body

        if not isinstance(result, dict):
            raise TelegramAPIError(
                "Telegram response is missing result.",
                retryable=True,
            )

        return result

    async def send_text(
        self,
        *,
        recipient_id: str,
        text: str,
    ) -> dict[str, Any]:
        destination = str(recipient_id).strip()
        message = text.strip()

        if not destination:
            raise ValueError("recipient_id is required.")

        _person_only(destination)

        if not message:
            raise ValueError("Message text is required.")

        result = await self._request(
            "sendMessage",
            {
                "chat_id": destination,
                "text": message,
            },
        )

        message_id = result.get("message_id")

        if message_id is None:
            raise TelegramAPIError(
                "Telegram accepted response has no message_id.",
                retryable=True,
            )

        return {
            "accepted": True,
            "provider_message_id": str(message_id),
            "provider": "telegram",
            "chat_id": str(
                result.get("chat", {}).get("id", destination)
            ),
        }

    async def edit_text(
        self,
        *,
        recipient_id: str,
        message_id: str,
        text: str,
    ) -> dict[str, Any]:
        """
        Replace the text of a message already sent to this chat.

        This is how a holding line becomes the answer: the person sees one
        message change instead of a second message arriving later. Telegram
        answers an edit that changes nothing with a 400 "message is not
        modified"; that is the text already being on screen, so it counts as
        accepted rather than as a failure.
        """
        destination = str(recipient_id).strip()
        message = text.strip()
        target = str(message_id).strip()

        if not destination:
            raise ValueError("recipient_id is required.")

        _person_only(destination)

        if not message:
            raise ValueError("Message text is required.")

        if not target:
            raise ValueError("message_id is required.")

        try:
            result = await self._request(
                "editMessageText",
                {
                    "chat_id": destination,
                    "message_id": int(target),
                    "text": message,
                },
            )
        except TelegramAPIError as exc:
            if "message is not modified" in str(exc).lower():
                return {
                    "accepted": True,
                    "provider_message_id": target,
                    "provider": "telegram",
                    "chat_id": destination,
                    "edited": True,
                }
            raise

        return {
            "accepted": True,
            "provider_message_id": str(
                result.get("message_id", target)
            ),
            "provider": "telegram",
            "chat_id": str(result.get("chat", {}).get("id", destination)),
            "edited": True,
        }

    async def set_reaction(
        self,
        *,
        recipient_id: str,
        message_id: str | int,
        emoji: str,
    ) -> bool:
        """Put an emoji reaction on a message. Best effort by design.

        A reaction is a courtesy, never a delivery: any failure comes back
        as False so the caller can carry on with the reply.
        """
        destination = str(recipient_id).strip()
        chosen = (emoji or "").strip()
        try:
            numeric_id = int(str(message_id).strip())
        except (TypeError, ValueError):
            return False
        if destination:
            _person_only(destination)
        if not destination or not chosen:
            return False
        try:
            await self._request(
                "setMessageReaction",
                {
                    "chat_id": destination,
                    "message_id": numeric_id,
                    "reaction": [{"type": "emoji", "emoji": chosen}],
                },
                allow_non_dict_result=True,
            )
        except Exception:
            return False
        return True

    MEDIA_METHODS = {
        "image": ("sendPhoto", "photo"),
        "document": ("sendDocument", "document"),
        "voice": ("sendVoice", "voice"),
        "audio": ("sendAudio", "audio"),
        "video": ("sendVideo", "video"),
    }

    async def fetch_file(
        self, file_id: str, *, max_bytes: int
    ) -> tuple[bytes, str | None]:
        """Download a file a user sent to the bot (getFile, then the bytes)."""
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=self.timeout, follow_redirects=False
        )
        try:
            meta = await client.post(
                f"{self.API_BASE}/bot{self.token}/getFile",
                json={"file_id": file_id},
            )
            body = meta.json() if meta.status_code < 400 else {}
            result = body.get("result") if isinstance(body, dict) else None
            path = result.get("file_path") if isinstance(result, dict) else None
            if not isinstance(path, str) or ".." in path:
                raise TelegramAPIError("Telegram getFile failed.")
            size = result.get("file_size")
            if isinstance(size, int) and size > max_bytes:
                raise ValueError("Media file is too large.")
            response = await client.get(
                f"{self.API_BASE}/file/bot{self.token}/{path}"
            )
            if response.status_code >= 400:
                raise TelegramAPIError("Telegram file download failed.")
            data = response.content
            if len(data) > max_bytes:
                raise ValueError("Media file is too large.")
            return data, None
        except httpx.TransportError as exc:
            raise TelegramAPIError("Telegram file download failed.") from exc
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
        """Send a photo, document, voice note or audio file as multipart."""
        if kind not in self.MEDIA_METHODS:
            raise ValueError(f"Unsupported media kind: {kind}")
        destination = str(recipient_id).strip()
        if not destination:
            raise ValueError("recipient_id is required.")

        _person_only(destination)
        if not data:
            raise ValueError("Media is empty.")

        method, field = self.MEDIA_METHODS[kind]
        form: dict[str, Any] = {"chat_id": destination}
        if caption and caption.strip():
            form["caption"] = caption.strip()[:1024]

        result = await self._request(
            method,
            form,
            files={field: (filename, data, mime_type)},
        )

        message_id = result.get("message_id")
        if message_id is None:
            raise TelegramAPIError(
                "Telegram accepted response has no message_id.",
                retryable=True,
            )
        return {
            "accepted": True,
            "provider_message_id": str(message_id),
            "provider": "telegram",
            "chat_id": str(result.get("chat", {}).get("id", destination)),
            "media_kind": kind,
            "file_id": str((result.get("document") or result.get("photo") or {}).get("file_id") or ""),
            "file_size": (result.get("document") or {}).get("file_size"),
        }

    async def send_template(
        self,
        *,
        recipient_id: str,
        template: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Telegram has no WhatsApp-style approved message templates.

        This method accepts a simple text payload to preserve the common
        adapter contract. Structured template payloads must include text.
        """
        if not isinstance(template, dict):
            raise ValueError("Telegram template payload must be an object.")

        message_text = template.get("text")

        if not isinstance(message_text, str) or not message_text.strip():
            raise ValueError(
                "Telegram template payload must contain non-empty text."
            )

        return await self.send_text(
            recipient_id=recipient_id,
            text=message_text,
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None