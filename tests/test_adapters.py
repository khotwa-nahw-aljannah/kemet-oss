"""How the provider adapters classify transport failures."""

import httpx
import pytest

from app.adapters.telegram import TelegramAPIError, TelegramAdapter
from app.adapters.whatsapp import WhatsAppAPIError, WhatsAppAdapter


def _telegram(client: httpx.AsyncClient) -> TelegramAdapter:
    return TelegramAdapter(credential="123456:test-token", client=client)


def _whatsapp(client: httpx.AsyncClient) -> WhatsAppAdapter:
    return WhatsAppAdapter(
        credential="test-access-token",
        phone_number_id="1234567890",
        client=client,
    )


@pytest.mark.asyncio
async def test_telegram_protocol_error_becomes_an_adapter_error():
    """
    A dropped or malformed connection surfaces as a transport error that is
    not a timeout. It has to leave the adapter as the adapter's own error so
    the caller can treat the send as uncertain instead of crashing.
    """

    def handler(request):
        raise httpx.RemoteProtocolError("peer closed connection", request=request)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(TelegramAPIError) as error:
            await _telegram(client).send_text(recipient_id="42", text="hi")

    assert error.value.retryable is True


@pytest.mark.asyncio
async def test_whatsapp_protocol_error_becomes_an_adapter_error():
    def handler(request):
        raise httpx.RemoteProtocolError("peer closed connection", request=request)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(WhatsAppAPIError) as error:
            await _whatsapp(client).send_text(
                recipient_id="15551234567",
                text="hi",
            )

    assert error.value.retryable is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status_code,expected_retryable",
    [(400, False), (503, True)],
)
async def test_telegram_unreadable_response_retryability(
    status_code,
    expected_retryable,
):
    """
    An unreadable body on a 4xx is a rejection, not a transient failure.
    Marking it retryable invites retries of a request the provider refused.
    """

    def handler(request):
        return httpx.Response(
            status_code,
            content=b"<html>not json</html>",
            headers={"content-type": "text/html"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(TelegramAPIError) as error:
            await _telegram(client).send_text(recipient_id="42", text="hi")

    assert error.value.retryable is expected_retryable


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status_code,expected_retryable",
    [(400, False), (503, True)],
)
async def test_whatsapp_unreadable_response_retryability(
    status_code,
    expected_retryable,
):
    def handler(request):
        return httpx.Response(
            status_code,
            content=b"<html>not json</html>",
            headers={"content-type": "text/html"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(WhatsAppAPIError) as error:
            await _whatsapp(client).send_text(
                recipient_id="15551234567",
                text="hi",
            )

    assert error.value.retryable is expected_retryable


@pytest.mark.asyncio
async def test_telegram_rate_limit_carries_the_wait_the_provider_asked_for():
    """A 429 is the one failure that proves nothing was sent.

    The provider says how long to wait; carrying that up is what lets the
    retry wait instead of aiming straight back at the same limit.
    """

    def handler(request):
        return httpx.Response(
            429,
            json={"ok": False, "description": "Too Many Requests"},
            headers={"Retry-After": "3"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(TelegramAPIError) as error:
            await _telegram(client).send_text(recipient_id="42", text="hi")

    assert error.value.status_code == 429
    assert error.value.retry_after == 3.0


@pytest.mark.asyncio
async def test_telegram_reads_the_rate_limit_wait_from_the_body():
    """Telegram's real 429 body carries the wait; it sends no header.

    This is the body the Bot API returns, verbatim. Reading only the header
    meant the retry slept the 0.5s default, hit the same window and took a
    second 429, so the reply was marked failed on the one channel he uses.
    """

    def handler(request):
        return httpx.Response(
            429,
            json={
                "ok": False,
                "error_code": 429,
                "description": "Too Many Requests: retry after 12",
                "parameters": {"retry_after": 12},
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(TelegramAPIError) as error:
            await _telegram(client).send_text(recipient_id="42", text="hi")

    assert error.value.status_code == 429
    assert error.value.retry_after == 12.0


@pytest.mark.asyncio
async def test_telegram_reads_the_wait_from_the_description_when_parameters_are_absent():
    """Some Bot API 429s state the wait only in the description."""

    def handler(request):
        return httpx.Response(
            429,
            json={
                "ok": False,
                "error_code": 429,
                "description": "Too Many Requests: retry after 9",
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(TelegramAPIError) as error:
            await _telegram(client).send_text(recipient_id="42", text="hi")

    assert error.value.retry_after == 9.0


@pytest.mark.asyncio
async def test_whatsapp_rate_limit_carries_the_wait_the_provider_asked_for():
    def handler(request):
        return httpx.Response(
            429,
            json={"error": {"message": "rate limited"}},
            headers={"Retry-After": "7"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(WhatsAppAPIError) as error:
            await _whatsapp(client).send_text(
                recipient_id="15551234567",
                text="hi",
            )

    assert error.value.status_code == 429
    assert error.value.retry_after == 7.0


@pytest.mark.asyncio
async def test_a_server_error_carries_no_retry_after():
    """Only a 429 tells us nothing was sent, so only a 429 has a wait."""

    def handler(request):
        return httpx.Response(
            503,
            json={"ok": False, "description": "server error"},
            headers={"Retry-After": "3"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(TelegramAPIError) as error:
            await _telegram(client).send_text(recipient_id="42", text="hi")

    assert error.value.retry_after is None
