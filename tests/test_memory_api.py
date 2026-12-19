"""شاشة «اللي كيميت فاكره»: قايمة + مسح بند، ومحدش يشوف ذاكرة غيره."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy import text

from app.api import router as api_router
from app.db import get_session
from app.memory_repository import MemoryRepository
from app.security import get_current_user
from tests.test_integration_outbox_flow import seed_connector

OWNER = uuid.uuid4()
OTHER = uuid.uuid4()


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
        # جلسة جديدة لكل طلب زي التطبيق الحقيقي — مشاركة جلسة واحدة بين
        # حلقتين مختلفتين بتعمل خطأ "different loop" مش عيب في الكود.
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


async def test_the_screen_lists_what_kemet_remembers(db_session, db_session_factory):
    await seed_connector(db_session, _identities(OWNER))
    await db_session.commit()
    repo = MemoryRepository(db_session)
    await repo.create(owner_id=OWNER, memory_type="fact",
                      content="أحمد في تالتة ثانوي أزهر — دفعة ٢٠٢٧")
    await repo.create(owner_id=OWNER, memory_type="preference",
                      content="بيحب الشرح بالخطوات")
    client = make_client(db_session_factory)

    body = client.get("/api/memory").json()

    assert body["count"] >= 2
    contents = [item["content"] for item in body["items"]]
    assert any("تالتة ثانوي" in c for c in contents)
    assert all(item["id"] for item in body["items"])


async def test_forgetting_an_item_removes_it_from_the_list(db_session, db_session_factory):
    await seed_connector(db_session, _identities(OWNER))
    await db_session.commit()
    repo = MemoryRepository(db_session)
    item = await repo.create(owner_id=OWNER, memory_type="fact",
                             content="معلومة هتتمسح")
    client = make_client(db_session_factory)

    deleted = client.delete(f"/api/memory/{item['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    after = client.get("/api/memory").json()
    assert all(str(item["id"]) != row["id"] for row in after["items"])


async def test_you_cannot_forget_someone_elses_memory(db_session, db_session_factory):
    await seed_connector(db_session, _identities(OWNER))
    await db_session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id) ON CONFLICT (id) DO NOTHING"),
        {"id": OTHER},
    )
    await db_session.commit()
    repo = MemoryRepository(db_session)
    foreign = await repo.create(owner_id=OTHER, memory_type="fact",
                                content="حاجة بتاعة حد تاني")
    client = make_client(db_session_factory)

    response = client.delete(f"/api/memory/{foreign['id']}")

    assert response.status_code == 404
    # ولسه موجودة لصاحبها
    still_there = await repo.list(owner_id=OTHER)
    assert any(str(row["id"]) == str(foreign["id"]) for row in still_there)


async def test_the_same_fact_twice_is_stored_once(db_session, db_session_factory):
    """نفس المعلومة بصياغة مختلفة = بند واحد، مش بندين."""
    await seed_connector(db_session, _identities(OWNER))
    await db_session.commit()
    client = make_client(db_session_factory)

    first = client.post("/api/memory", json={"memory_type": "fact",
                                            "content": "أحمد في تالتة ثانوي أزهر"})
    assert first.status_code == 201
    assert first.json()["deduped"] is False

    second = client.post("/api/memory", json={"memory_type": "fact",
                                             "content": "احمد فى تالته ثانوى ازهر"})
    assert second.status_code == 201
    assert second.json()["deduped"] is True
    assert second.json()["item"]["id"] == first.json()["item"]["id"]

    listing = client.get("/api/memory").json()
    matching = [row for row in listing["items"] if "ثانوي" in row["content"]]
    assert len(matching) == 1


async def test_a_wrong_school_year_is_refused_before_it_is_stored(db_session, db_session_factory):
    """معلومة غلط عن سنته الدراسية أخطر من مفيش معلومة — بترفض."""
    await seed_connector(db_session, _identities(OWNER))
    await db_session.commit()
    client = make_client(db_session_factory)

    response = client.post("/api/memory", json={"memory_type": "fact",
                                                "content": "أحمد في تانية ثانوي أزهر"})

    assert response.status_code == 422
    assert "تالتة ثانوي" in response.json()["detail"]["error"]["message"]
    assert client.get("/api/memory").json()["count"] == 0


async def test_the_owner_can_edit_an_item_not_only_delete_it(db_session, db_session_factory):
    await seed_connector(db_session, _identities(OWNER))
    await db_session.commit()
    client = make_client(db_session_factory)
    created = client.post("/api/memory", json={"memory_type": "fact",
                                              "content": "أحمد في تالتة ثانوي"}).json()

    edited = client.patch(f"/api/memory/{created['item']['id']}",
                          json={"content": "أحمد في تالتة ثانوي أزهر — دفعة ٢٠٢٧"})

    assert edited.status_code == 200
    assert "دفعة ٢٠٢٧" in edited.json()["item"]["content"]
    listing = client.get("/api/memory").json()
    assert any("دفعة ٢٠٢٧" in row["content"] for row in listing["items"])


async def test_existing_duplicates_can_be_merged(db_session):
    await seed_connector(db_session, _identities(OWNER))
    await db_session.commit()
    repo = MemoryRepository(db_session)
    first = await repo.create(owner_id=OWNER, memory_type="fact", content="بيحب الفيزياء")
    await db_session.execute(
        text("INSERT INTO public.kemet_memory_items "
             "(id, owner_id, memory_type, content, metadata, created_at, updated_at) "
             "VALUES (gen_random_uuid(), :owner, 'fact', :content, '{}'::jsonb, NOW(), NOW())"),
        {"owner": OWNER, "content": "بيحب مادة الفيزياء"},
    )
    await db_session.commit()

    removed = await repo.merge_duplicates(owner_id=OWNER)

    assert removed == 1
    remaining = await repo.list(owner_id=OWNER)
    assert len(remaining) == 1
    assert str(remaining[0]["id"]) == str(first["id"])   # الأقدم هو اللي فضل
