"""Pagination behaviour of the task queue listing."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.auth_service import AuthService
from app.task_repository import TaskRepository

PASSWORD = "correct-horse-battery"


@pytest.fixture
def email():
    return f"tasks-{uuid.uuid4().hex[:12]}@example.com"


@pytest.mark.asyncio
async def test_list_owned_breaks_created_at_ties_by_id(db_session_factory, email):
    """
    Tasks created in the same transaction share created_at. Ordering on the
    timestamp alone leaves their relative order undefined, so a page can
    repeat a task or drop one while a client walks through pages. The
    listing must fall back to the id so paging is stable.
    """
    async with db_session_factory() as session:
        owner = await AuthService(session).register(
            email=email,
            password=PASSWORD,
            display_name="Queue Owner",
        )

        repository = TaskRepository(session)
        for index in range(5):
            await repository.create(
                owner_id=owner["id"],
                task_type="noop",
                payload={"index": index},
            )

        shared_timestamp = datetime.now(timezone.utc) - timedelta(minutes=5)
        await session.execute(
            text(
                """
                UPDATE public.kemet_tasks
                SET created_at = :stamp, updated_at = :stamp
                WHERE owner_id = :owner_id
                """
            ),
            {"stamp": shared_timestamp, "owner_id": owner["id"]},
        )
        await session.commit()

        pages = []
        for offset in (0, 2, 4):
            pages.extend(
                await repository.list_owned(
                    owner_id=owner["id"],
                    limit=2,
                    offset=offset,
                )
            )

    listed_ids = [task["id"] for task in pages]

    assert len(listed_ids) == 5
    assert len(set(listed_ids)) == 5
    assert listed_ids == sorted(listed_ids, reverse=True)
