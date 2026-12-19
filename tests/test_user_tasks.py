"""مهام المستخدم: مصدر حقيقة واحد على السيرفر، انتقالات مسموحة، وعزل مالك.

القواعد تحت الاختبار: الانتقال الممنوع بيترفض، مفيش حذف (شطب بس)، الوقت
المش مذكور مبيتخترعش، مهمة واحدة بنفس العنوان ونفس الوقت، والمالك مايشوفش
مهام مالك تاني. و`kemet_tasks` (طابور شغل السيرفر) مالوش دعوة.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import user_tasks
from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user


def _client(db_session_factory, owner_id):
    app = FastAPI()
    app.include_router(api_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=owner_id, user_id=owner_id
    )
    return TestClient(app, raise_server_exceptions=False)


async def _owner(session):
    owner_id = uuid.uuid4()
    await session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner_id}
    )
    await session.commit()
    return owner_id


async def test_a_task_is_created_and_shows_in_the_list(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)

    created = client.post("/api/tasks", json={"title": "مراجعة النحو بكرة"})
    assert created.status_code == 200
    assert created.json()["status"] == "new"

    listed = client.get("/api/tasks")
    assert listed.status_code == 200
    assert [item["title"] for item in listed.json()["items"]] == ["مراجعة النحو بكرة"]


async def test_an_allowed_transition_passes(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    task_id = client.post("/api/tasks", json={"title": "حل تمارين"}).json()["id"]

    moved = client.patch(f"/api/tasks/{task_id}", json={"status": "active"})
    assert moved.status_code == 200
    assert moved.json()["status"] == "active"


async def test_a_forbidden_transition_is_refused_with_a_reason(
    db_session_factory, db_session
):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    task_id = client.post("/api/tasks", json={"title": "قراءة"}).json()["id"]

    # new → done مش في جدول الانتقالات.
    refused = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert refused.status_code == 422
    assert "مش مسموح" in refused.json()["detail"]


async def test_a_task_without_a_time_keeps_a_null_due(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)

    created = client.post("/api/tasks", json={"title": "أراجع الملاحظات"}).json()
    assert created["due_at"] is None

    row = (
        await db_session.execute(
            text("SELECT due_at FROM kemet_user_tasks WHERE id = :id"),
            {"id": uuid.UUID(created["id"])},
        )
    ).scalar()
    assert row is None


async def test_the_same_title_and_time_is_one_task(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    due = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

    first = client.post("/api/tasks", json={"title": "مراجعة", "due_at": due}).json()
    second = client.post("/api/tasks", json={"title": "  مراجعة ", "due_at": due}).json()

    assert first["created"] is True
    assert second["created"] is False
    assert first["id"] == second["id"]

    # نفس العنوان بوقت تاني مهمة تانية.
    later = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    third = client.post("/api/tasks", json={"title": "مراجعة", "due_at": later}).json()
    assert third["created"] is True
    assert third["id"] != first["id"]


async def test_another_owner_neither_sees_nor_moves_the_task(
    db_session_factory, db_session
):
    owner_id = await _owner(db_session)
    other_id = await _owner(db_session)

    mine = _client(db_session_factory, owner_id)
    task_id = mine.post("/api/tasks", json={"title": "مهمتي"}).json()["id"]

    theirs = _client(db_session_factory, other_id)
    assert theirs.get("/api/tasks").json()["items"] == []
    assert theirs.patch(f"/api/tasks/{task_id}", json={"status": "active"}).status_code == 422


async def test_dropping_is_not_deleting(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    task_id = client.post("/api/tasks", json={"title": "مهمة قديمة"}).json()["id"]

    assert client.patch(f"/api/tasks/{task_id}", json={"status": "dropped"}).status_code == 200

    row = (
        await db_session.execute(
            text("SELECT status FROM kemet_user_tasks WHERE id = :id"),
            {"id": uuid.UUID(task_id)},
        )
    ).scalar()
    assert row == "dropped"


async def test_every_transition_is_recorded(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    task_id = client.post("/api/tasks", json={"title": "خطة"}).json()["id"]
    client.patch(f"/api/tasks/{task_id}", json={"status": "active"})
    client.patch(f"/api/tasks/{task_id}", json={"status": "done"})

    events = client.get(f"/api/tasks/{task_id}/history").json()["items"]
    assert [(event["from"], event["to"]) for event in events] == [
        (None, "new"),
        ("new", "active"),
        ("active", "done"),
    ]


async def test_the_screen_groups_read_the_same_way(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    now = datetime.now(timezone.utc)

    today = client.post(
        "/api/tasks", json={"title": "النهاردة", "due_at": now.isoformat()}
    ).json()
    week = client.post(
        "/api/tasks",
        json={"title": "الأسبوع", "due_at": (now + timedelta(days=4)).isoformat()},
    ).json()
    undated = client.post("/api/tasks", json={"title": "بلا وقت"}).json()
    client.patch(f"/api/tasks/{today['id']}", json={"status": "active"})
    client.patch(f"/api/tasks/{today['id']}", json={"status": "done"})

    groups = client.get("/api/tasks").json()["groups"]
    assert [item["id"] for item in groups["today"]] == []
    assert [item["id"] for item in groups["done"]] == [today["id"]]
    assert [item["id"] for item in groups["week"]] == [week["id"]]
    assert [item["id"] for item in groups["no_due"]] == [undated["id"]]
    assert len(groups["all"]) == 3


async def test_the_server_job_queue_is_not_touched(db_session_factory, db_session):
    owner_id = await _owner(db_session)
    client = _client(db_session_factory, owner_id)
    client.post("/api/tasks", json={"title": "مهمة"})

    jobs = (
        await db_session.execute(text("SELECT count(*) FROM kemet_tasks"))
    ).scalar()
    assert jobs == 0


def test_group_of_places_tasks_by_time():
    now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
    assert user_tasks.group_of({"status": "new", "due_at": None}, now=now) == "no_due"
    assert (
        user_tasks.group_of(
            {"status": "new", "due_at": now.isoformat()}, now=now
        )
        == "today"
    )
    assert (
        user_tasks.group_of(
            {"status": "new", "due_at": (now + timedelta(days=3)).isoformat()}, now=now
        )
        == "week"
    )
    assert user_tasks.group_of({"status": "done", "due_at": None}, now=now) == "done"
