"""مراقب الروابط: الميت يتشال، واللي مش متأكدين منه يفضل."""

import httpx
import pytest

from app import link_check


def _transport(responses):
    def handler(request: httpx.Request) -> httpx.Response:
        return responses.get(str(request.url), httpx.Response(200))
    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_a_404_link_is_dead():
    transport = _transport({"https://example.com/dead": httpx.Response(404)})

    assert await link_check.alive(["https://example.com/dead"],
                                 transport=transport) == {"https://example.com/dead": False}


@pytest.mark.asyncio
async def test_a_live_link_stays():
    transport = _transport({"https://example.com/ok": httpx.Response(200)})

    assert await link_check.alive(["https://example.com/ok"],
                                  transport=transport) == {"https://example.com/ok": True}


@pytest.mark.asyncio
async def test_a_timeout_is_not_proof_of_death():
    def handler(request):
        raise httpx.ReadTimeout("slow")

    transport = httpx.MockTransport(handler)

    assert await link_check.alive(["https://example.com/slow"],
                                  transport=transport) == {"https://example.com/slow": True}


@pytest.mark.asyncio
async def test_only_the_first_four_links_are_checked():
    urls = [f"https://example.com/{index}" for index in range(7)]

    checked = await link_check.alive(urls, transport=_transport({}))

    assert len(checked) == link_check.MAX_CHECKED


@pytest.mark.asyncio
async def test_dead_rows_are_dropped_and_counted():
    rows = [{"title": "حي", "url": "https://example.com/ok"},
            {"title": "ميت", "url": "https://example.com/dead"}]
    transport = _transport({"https://example.com/dead": httpx.Response(404)})

    kept, dropped = await link_check.live_rows(rows, transport=transport)

    assert [row["title"] for row in kept] == ["حي"]
    assert dropped == 1
