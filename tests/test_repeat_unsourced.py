"""كشف الادعاء المتكرر بلا إثبات."""

import uuid

import pytest

from app.brain.claim_ledger import Claim, LedgerEntry, SupportSpan, record, repeated_unsourced


def _entry(sentence, sourced=False):
    claim = Claim(sentence=sentence, claim_type="named_fact", figure=None, subject_key=None)
    spans = (SupportSpan(sentence="نص من المصدر", domain="example.com"),) if sourced else ()
    return LedgerEntry(claim=claim, spans=spans)


async def _seed_user(session, owner):
    from sqlalchemy import text

    await session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"
             " ON CONFLICT (id) DO NOTHING"),
        {"i": owner, "e": f"repeat-{str(owner)[:8]}@example.com"})
    await session.commit()


async def _save(session, owner, sentence, times=1, sourced=False):
    await _seed_user(session, owner)
    for _ in range(times):
        await record(session, owner_id=owner, turn_id=None, surface="app",
                     entries=[_entry(sentence, sourced)])
    await session.commit()


@pytest.mark.asyncio(loop_scope="function")
async def test_a_claim_said_twice_without_a_source_is_flagged(db_session_factory):
    owner = uuid.uuid4()
    async with db_session_factory() as session:
        await _save(session, owner, "المنهج اتغير السنة دي", times=2)
        found = await repeated_unsourced(session, owner_id=owner)

    assert [item.sentence for item in found] == ["المنهج اتغير السنة دي"]
    assert found[0].times == 2
    assert "2 مرات" in found[0].line()


@pytest.mark.asyncio(loop_scope="function")
async def test_a_sourced_claim_is_never_flagged(db_session_factory):
    owner = uuid.uuid4()
    async with db_session_factory() as session:
        await _save(session, owner, "الماء بيغلي عند مية درجة", times=3, sourced=True)
        assert await repeated_unsourced(session, owner_id=owner) == []


@pytest.mark.asyncio(loop_scope="function")
async def test_a_single_unsourced_claim_is_not_enough(db_session_factory):
    owner = uuid.uuid4()
    async with db_session_factory() as session:
        await _save(session, owner, "الامتحان يوم التلات", times=1)
        assert await repeated_unsourced(session, owner_id=owner) == []


@pytest.mark.asyncio(loop_scope="function")
async def test_another_owner_claims_do_not_count(db_session_factory):
    mine, other = uuid.uuid4(), uuid.uuid4()
    async with db_session_factory() as session:
        await _save(session, other, "الامتحان يوم التلات", times=3)
        assert await repeated_unsourced(session, owner_id=mine) == []


@pytest.mark.asyncio(loop_scope="function")
async def test_the_endpoint_lists_the_repeated_claims(db_session_factory):
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import router as api_router
    from app.db import get_session
    from app.security import get_current_user

    owner = uuid.uuid4()
    async with db_session_factory() as session:
        await _save(session, owner, "المنهج اتغير السنة دي", times=2)

    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))

    response = TestClient(app, raise_server_exceptions=False).get("/api/claims/repeated")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert "من غير مصدر" in body["claims"][0]["line"]
