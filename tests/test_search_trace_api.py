"""The search trace is for probe accounts only.

It exists so an acceptance question can be followed layer by layer instead of
guessed at, and it must not spend the student's daily search budget.
"""

from types import SimpleNamespace

import uuid

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from sqlalchemy import text

from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user


def _app(session, user):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        yield session

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_session] = _session
    return app


async def _user(db_session, email):
    user_id = uuid.uuid4()
    await db_session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"),
        {"i": user_id, "e": email},
    )
    await db_session.commit()
    return SimpleNamespace(id=str(user_id), email=email)


async def test_a_normal_account_cannot_read_the_trace(db_session):
    user = await _user(db_session, "ahmed@example.org")
    async with AsyncClient(transport=ASGITransport(app=_app(db_session, user)),
                           base_url="http://test") as client:
        response = await client.post("/api/search-trace", json={"query": "سعر لابتوب"})
    assert response.status_code == 403


async def test_a_probe_account_gets_the_trace_without_spending(db_session, monkeypatch):
    from app import web_search

    seen = {}

    async def fake_outcome(question, **kwargs):
        seen.update(kwargs)
        return web_search.SearchOutcome("ok", [{"url": "https://2b.com.eg/x",
                                                "title": "Lenovo"}],
                                        providers=["duckduckgo", "serper"],
                                        attempts=3)

    monkeypatch.setattr(web_search, "search_outcome", fake_outcome)
    user = await _user(db_session, "qa-1@example.com")
    async with AsyncClient(transport=ASGITransport(app=_app(db_session, user)),
                           base_url="http://test") as client:
        response = await client.post("/api/search-trace", json={"query": "سعر لابتوب"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "ok" and body["providers"] == ["duckduckgo", "serper"]
    assert body["urls"] == ["https://2b.com.eg/x"]
    assert seen.get("exempt") is True
