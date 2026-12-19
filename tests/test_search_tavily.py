"""Tavily كطبقة أخيرة: مفتاح، سقف يومي، وما يخترعش نتايج."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import text

from app import search_budget, search_tavily


class _Response:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


class _Client:
    def __init__(self, response):
        self.response = response
        self.calls: list[dict] = []

    async def post(self, url, **kwargs):
        self.calls.append({"url": url, **kwargs})
        return self.response

    async def aclose(self):
        return None


PAYLOAD = {"results": [
    {"title": "سعر الدولار اليوم", "url": "https://example.com/usd",
     "content": "  الدولار  ٤٨.٥ جنيه  "},
    {"title": "بدون لينك", "url": "", "content": "x"},
]}


def test_results_are_parsed_with_their_real_links():
    rows = search_tavily.parse(PAYLOAD, limit=5)

    assert len(rows) == 1
    assert rows[0]["url"] == "https://example.com/usd"
    assert rows[0]["snippet"] == "الدولار ٤٨.٥ جنيه"


def test_no_key_means_no_call_at_all():
    client = _Client(_Response(200, PAYLOAD))

    import asyncio

    rows = asyncio.run(search_tavily.search("أي حاجة", client=client, key=""))

    assert rows == []
    assert client.calls == []


async def test_a_200_with_results_is_returned():
    client = _Client(_Response(200, PAYLOAD))

    rows = await search_tavily.search("سعر الدولار", client=client,
                                      key="tvly-test", spend=False)

    assert len(rows) == 1
    assert client.calls[0]["headers"]["Authorization"] == "Bearer tvly-test"
    assert client.calls[0]["json"]["query"] == "سعر الدولار"


async def test_a_refused_request_is_an_empty_result_not_a_guess():
    client = _Client(_Response(429))

    assert await search_tavily.search("سؤال", client=client, key="tvly-test",
                                      spend=False) == []


async def test_a_non_json_answer_is_an_empty_result():
    client = _Client(_Response(200, None))

    assert await search_tavily.search("سؤال", client=client, key="tvly-test",
                                      spend=False) == []


def test_the_key_is_read_from_the_environment(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "tavily_api_key", "tvly-env", raising=False)

    assert search_tavily.api_key() == "tvly-env"
    assert search_tavily.available() is True


def test_the_daily_budget_has_a_hard_cap(monkeypatch):
    assert search_budget.DAILY_LIMIT <= 20      # حصة خطوة محمية
    assert search_budget.limit_for("kemet") == 4
    assert search_budget.limit_for("khotwa") == 8


async def test_spending_stops_at_the_limit(db_session, db_session_factory, monkeypatch):
    from app import db as db_module

    class _Factory:
        def __call__(self):
            session = db_session

            class _Context:
                async def __aenter__(self_inner):
                    return session

                async def __aexit__(self_inner, *exc):
                    return False

            return _Context()

    monkeypatch.setattr(db_module, "SessionFactory", _Factory())
    await search_budget.ensure_table(db_session)
    await db_session.commit()
    day = date(2026, 1, (uuid.uuid4().int % 27) + 1)
    await db_session.execute(
        text(f"DELETE FROM {search_budget.TABLE} WHERE day = :d"), {"d": day})
    await db_session.commit()

    first = await search_budget.try_spend(day)
    assert first["allowed"] is True and first["used"] == 1

    await db_session.execute(
        text(f"UPDATE {search_budget.TABLE} SET used = :u WHERE day = :d"),
        {"u": search_budget.DAILY_LIMIT, "d": day})
    await db_session.commit()

    blocked = await search_budget.try_spend(day)
    assert blocked["allowed"] is False
    assert blocked["left"] == 0

    state = await search_budget.usage(db_session, day=day)
    assert state["used"] == search_budget.DAILY_LIMIT


async def test_the_provider_is_not_called_when_the_budget_is_spent(monkeypatch):
    async def blocked(day=None):
        return {"allowed": False, "used": search_budget.DAILY_LIMIT,
                "limit": search_budget.DAILY_LIMIT, "left": 0}

    monkeypatch.setattr(search_budget, "try_spend", blocked)
    client = _Client(_Response(200, PAYLOAD))

    rows = await search_tavily.search("سؤال", client=client, key="tvly-test")

    assert rows == []
    assert client.calls == []


def test_the_identity_says_the_difference_between_found_and_known():
    from app.brain import identity

    text_body = identity.IDENTITY
    # القاعدة اتغيّرت ١٩ ديسمبر: مفيش سطر عن المصدر لما مفيش مصدر.
    assert "مفيش سطر مصدر خالص" in text_body
    assert "بحثت" in text_body and "ملقيتش" in text_body


async def test_kemet_stops_at_four_while_khotwa_still_has_its_share(
        db_session, db_session_factory, monkeypatch):
    """الحصة مقسومة بالاسم: كيميت ٤، وخطوة ٨، وعدّاد كيميت مايقفلش خطوة."""
    from app import db as db_module

    class _Factory:
        def __call__(self):
            session = db_session

            class _Context:
                async def __aenter__(self_inner):
                    return session

                async def __aexit__(self_inner, *exc):
                    return False

            return _Context()

    monkeypatch.setattr(db_module, "SessionFactory", _Factory())
    await search_budget.ensure_table(db_session)
    day = date(2026, 3, (uuid.uuid4().int % 27) + 1)
    await db_session.execute(
        text(f"DELETE FROM {search_budget.TABLE} WHERE day = :d"), {"d": day})
    await db_session.commit()

    spent = [await search_budget.try_spend(day, "kemet") for _ in range(5)]
    assert [item["allowed"] for item in spent] == [True, True, True, True, False]
    assert spent[-1]["left"] == 0

    khotwa = await search_budget.try_spend(day, "khotwa")
    assert khotwa["allowed"] is True and khotwa["limit"] == 8
    assert khotwa["left"] == 7

    kemet_state = await search_budget.usage(db_session, day=day, product="kemet")
    khotwa_state = await search_budget.usage(db_session, day=day, product="khotwa")
    assert kemet_state["used"] == 4 and kemet_state["limit"] == 4
    assert khotwa_state["used"] == 1 and khotwa_state["limit"] == 8
