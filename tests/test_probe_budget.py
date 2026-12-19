"""Probe traffic does not spend the student's search budget.

The acceptance probes asked the live chat the same two questions again and
again, and every one of them took a paid search out of the four the student
has that day. The old guard looked for an email on the session user object,
which has no email at all, so it never fired.
"""

import uuid

from sqlalchemy import text

from app import probe, search_budget


async def _account(db_session, email):
    user_id = uuid.uuid4()
    await db_session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"),
        {"i": user_id, "e": email},
    )
    await db_session.commit()
    return type("U", (), {"id": str(user_id)})()


async def test_a_probe_account_is_recognised_from_the_stored_email(db_session):
    probe_user = await _account(db_session, "qa-42@example.com")
    real_user = await _account(db_session, "ahmed@example.org")

    assert await probe.is_probe_account(db_session, probe_user) is True
    assert await probe.is_probe_account(db_session, real_user) is False


def _bind_to_test_db(monkeypatch, db_session):
    """try_spend بيفتح جلسته من app.db، فلازم يشوف قاعدة الاختبار."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app import db as db_module

    factory = async_sessionmaker(bind=db_session.bind, expire_on_commit=False)
    monkeypatch.setattr(db_module, "SessionFactory", factory)


async def test_a_probe_search_is_not_counted_against_the_student(db_session, monkeypatch):
    _bind_to_test_db(monkeypatch, db_session)
    with probe.probe_scope(True):
        result = await search_budget.try_spend(product="kemet")
    rows = (await db_session.execute(text(
        "SELECT coalesce(sum(used), 0) FROM public.kemet_search_budget_v2 "
        "WHERE product = 'kemet'"))).scalar()
    assert result["allowed"] is True
    assert int(rows or 0) == 0


async def test_a_real_search_is_counted(db_session, monkeypatch):
    _bind_to_test_db(monkeypatch, db_session)
    with probe.probe_scope(False):
        result = await search_budget.try_spend(product="khotwa")
    rows = (await db_session.execute(text(
        "SELECT coalesce(sum(used), 0) FROM public.kemet_search_budget_v2 "
        "WHERE product = 'khotwa'"))).scalar()
    assert result["allowed"] is True
    assert int(rows or 0) >= 1
