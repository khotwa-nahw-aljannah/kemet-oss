"""مصدر الحقيقة: مين قالها وإمتى، من مسار الشات نفسه.

القاعدة: أي حقيقة بتتحفظ من كلامه لازم تبقى عارفة وقت ما اتقالت — مش وقت
ما اتخزنت ولا فاضي. حقيقة من غير وقت بتبان كأنها من غير مصدر.
"""

import uuid
from types import SimpleNamespace

import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api import router as api_router
from app.brain.drafting import BrainService
from app.db import get_session
from app.security import get_current_user

from tests.test_brain_drafting import ScriptedClient, account_for, brain_settings
from tests.test_integration_outbox_flow import seed_connector

OWNER = uuid.uuid4()


def _identities(owner):
    return {"owner_id": owner, "account_id": uuid.uuid4(),
            "recipient_id": uuid.uuid4(), "outbox_id": uuid.uuid4()}


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


def make_client(factory, owner=OWNER):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


async def test_a_memory_added_by_hand_knows_when_it_was_said(db_session, db_session_factory):
    await seed_connector(db_session, _identities(OWNER))
    await db_session.commit()
    client = make_client(db_session_factory)

    response = client.post("/api/memory", json={
        "memory_type": "fact", "content": "بيحب الكيميا", "source": "user"})

    assert response.status_code == 201
    item = response.json()["item"]
    assert item["said_at"], "المصدر لازم يقول إمتى اتقالت"
    assert item["source"] == "user"


async def test_a_statement_from_chat_records_when_it_was_said(db_session):
    identities = _identities(OWNER)
    await seed_connector(db_session, identities)
    service = BrainService(db_session, settings=brain_settings(),
                           client=ScriptedClient("تمام يا أحمد."))

    await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="أنا بحب الكيميا أكتر من الفيزيا",
        provider_message_id="wamid.SAID",
    )

    row = (await db_session.execute(text(
        "SELECT metadata->>'said_at' AS said_at, metadata->>'source' AS source"
        " FROM public.kemet_memory_items WHERE owner_id = :o"
        " AND metadata->>'source_message_id' = 'wamid.SAID' LIMIT 1"
    ), {"o": OWNER})).mappings().first()

    assert row is not None, "كلامه لازم يتحفظ"
    assert row["said_at"], "لازم وقت للكلام"
    assert row["source"] == "inbound"
