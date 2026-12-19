"""The study table image: schedule math, drawing, and the endpoint."""

import uuid
from datetime import date, time
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import config as config_module
from app import study_table, study_table_api
from app.db import get_session
from app.security import get_current_user
from app.study_table import Plan, Row, StudyTableError, build_schedule, plan_from_payload

from tests.test_integration_outbox_flow import seed_connector

pytest.importorskip("PIL")


def test_the_schedule_has_five_minute_breaks_between_rows():
    plan = Plan(
        day=date(2026, 12, 5),
        start=time(16, 0),
        rows=[Row("رياضيات", 45, 30), Row("فيزياء", 45, 30)],
    )
    schedule = build_schedule(plan)

    assert schedule[0]["start"] == "16:00"
    assert schedule[0]["study_end"] == "16:45"
    assert schedule[0]["solve_start"] == "16:50"
    assert schedule[0]["end"] == "17:20"
    # five minutes after the first row ends, the next one starts
    assert schedule[1]["start"] == "17:25"
    assert schedule[1]["last"] is True


def test_an_empty_plan_is_refused():
    with pytest.raises(StudyTableError):
        build_schedule(Plan(day=date(2026, 12, 5), rows=[]))


def test_the_payload_is_read_leniently():
    plan = plan_from_payload(
        {
            "day": "2026-12-05",
            "start_time": "17:30",
            "rows": [
                {"subject": "كيمياء", "study_minutes": 30, "solve_minutes": 20},
                {"subject": "   "},
            ],
        }
    )
    assert plan.start == time(17, 30)
    assert len(plan.rows) == 1 and plan.rows[0].subject == "كيمياء"

    with pytest.raises(StudyTableError):
        plan_from_payload({"rows": [], "start_time": "oops"})


def test_the_image_is_drawn_with_arabic_and_is_not_blank():
    from PIL import Image
    import io

    plan = Plan(
        day=date(2026, 12, 5),
        start=time(16, 0),
        rows=[
            Row("رياضيات", 45, 30),
            Row("فيزياء", 45, 30),
            Row("كيمياء", 30, 30),
        ],
    )
    png = study_table.render(plan)

    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    image = Image.open(io.BytesIO(png))
    assert image.size[0] == study_table.WIDTH
    assert image.size[1] > 800

    # The background colour must not be the only colour in the image.
    colours = image.convert("RGB").getcolors(maxcolors=100000)
    assert colours is not None and len(colours) > 20


# ---------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
    }


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module.settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(study_table_api, "settings", config_module.settings)
    return str(tmp_path)


@pytest.fixture
def client(db_session_factory, identities, data_dir):
    app = FastAPI()
    app.include_router(study_table_api.router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=identities["owner_id"], user_id=identities["owner_id"]
    )
    return TestClient(app, raise_server_exceptions=False)


async def test_the_endpoint_saves_an_image_ready_to_be_drafted(
    db_session, identities, client
):
    await seed_connector(db_session, identities)
    await db_session.commit()

    created = client.post(
        "/api/study-table",
        json={
            "day": "2026-12-05",
            "start_time": "16:00",
            "rows": [
                {"subject": "رياضيات", "study_minutes": 45, "solve_minutes": 30},
                {"subject": "فيزياء", "study_minutes": 45, "solve_minutes": 30},
            ],
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["kind"] == "image"
    assert body["filename"] == "study-2026-12-05.png"
    assert body["byte_size"] > 5000

    empty = client.post("/api/study-table", json={"rows": []})
    assert empty.status_code == 422

    bad_time = client.post(
        "/api/study-table", json={"start_time": "nope", "rows": [{"subject": "x"}]}
    )
    assert bad_time.status_code == 422

    capabilities = client.get("/api/study-table/capabilities").json()
    assert capabilities["available"] is True
    assert capabilities["engine"] == "Pillow"
