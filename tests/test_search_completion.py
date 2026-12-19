"""A search that cannot finish still ends with one last line.

He asked for searches that keep going, and the reply says "لسه بدور". That
promise is only kept if the worker always lands somewhere. These tests hold
the two ways it used to land nowhere: an error that reaches the attempt cap,
and a search still running when every round is spent.
"""

import pytest
from sqlalchemy import text

from app import image_gen, search_followup
from app.brain import drafting as drafting_module
from app.brain import grounding

from tests.test_brain_drafting import (  # noqa: F401  (fixtures)
    account_for,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector


async def _queue(db_session_factory, identities, *, attempts=0, round_no=1):
    async with db_session_factory() as session:
        await seed_connector(session, identities)
        await search_followup.queue_followup(
            session,
            owner_id=identities["owner_id"],
            connector_account_id=identities["account_id"],
            recipient_id=identities["recipient_id"],
            provider="whatsapp",
            question="بكام اشتراك يوتيوب بريميوم؟",
            cursor=(1, 0),
        )
        await session.execute(
            text(
                "UPDATE public.kemet_search_followups "
                "SET attempts_used = :attempts, round_no = :round_no"
            ),
            {"attempts": attempts, "round_no": round_no},
        )
        await session.commit()


async def _outbox(db_session_factory):
    async with db_session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT payload->>'text' AS body "
                    "FROM public.kemet_connector_outbox ORDER BY created_at"
                )
            )
        ).mappings().all()
        followups = (
            await session.execute(
                text("SELECT status, attempts_used FROM public.kemet_search_followups")
            )
        ).mappings().all()
    return [row["body"] for row in rows], followups


async def test_a_followup_that_keeps_failing_ends_with_one_honest_line(
    db_session_factory, identities, monkeypatch
):
    await _queue(
        db_session_factory, identities, attempts=search_followup.MAX_ROUNDS - 1
    )

    async def broken(self, **_kwargs):
        raise RuntimeError("the search backend is down")

    monkeypatch.setattr(drafting_module.BrainService, "continue_search", broken)

    counts = await search_followup.fire_due_followups(db_session_factory)
    assert counts["failed"] == 1

    bodies, followups = await _outbox(db_session_factory)
    assert bodies == [grounding.HONEST_UNCERTAIN]
    assert followups[0]["status"] == "failed"

    # The row is closed, so a second pass adds nothing: one line, at the end.
    await search_followup.fire_due_followups(db_session_factory)
    bodies, _ = await _outbox(db_session_factory)
    assert bodies == [grounding.HONEST_UNCERTAIN]


async def test_a_search_still_running_at_the_last_round_lands_on_the_honest_line(
    db_session_factory, identities, monkeypatch
):
    await _queue(
        db_session_factory, identities, round_no=search_followup.MAX_ROUNDS
    )

    async def still_running(self, **_kwargs):
        return {"status": "running", "cursor": (2, 1), "round_no": 3}

    monkeypatch.setattr(
        drafting_module.BrainService, "continue_search", still_running
    )

    counts = await search_followup.fire_due_followups(db_session_factory)
    assert counts["failed"] == 1

    bodies, followups = await _outbox(db_session_factory)
    assert bodies == [grounding.HONEST_UNCERTAIN]
    assert followups[0]["status"] == "failed"


def test_the_plain_cloudflare_names_are_accepted(monkeypatch):
    """One secret, one name: the code reads the plain Cloudflare variables."""
    for name in (
        "KEMET_IMAGE_CF_TOKEN",
        "KEMET_IMAGE_CF_ACCOUNT_ID",
        "CLOUDFLARE_API_TOKEN",
        "CLOUDFLARE_ACCOUNT_ID",
        "KEMET_IMAGE_GEN",
    ):
        monkeypatch.delenv(name, raising=False)

    assert image_gen.cf_token() == ""
    assert image_gen.cf_account() == ""
    assert image_gen.enabled() is False

    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "token-value")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-value")
    monkeypatch.setenv("KEMET_IMAGE_GEN", "on")

    assert image_gen.cf_token() == "token-value"
    assert image_gen.cf_account() == "account-value"
    assert image_gen.enabled() is True

    # The image-specific names still win when they are set.
    monkeypatch.setenv("KEMET_IMAGE_CF_TOKEN", "image-token")
    assert image_gen.cf_token() == "image-token"


async def test_a_question_asked_before_gets_the_asked_before_line(
    db_session_factory, identities, monkeypatch
):
    """The second ask is told it was asked before, in its own words."""
    from app import student_memory

    async with db_session_factory() as session:
        await student_memory.record_miss(
            session,
            "whatsapp",
            str(identities["recipient_id"]),
            question="بكام اشتراك يوتيوب بريميوم؟",
        )
    await _queue(
        db_session_factory, identities, attempts=search_followup.MAX_ROUNDS - 1
    )

    async def broken(self, **_kwargs):
        raise RuntimeError("the search backend is down")

    monkeypatch.setattr(drafting_module.BrainService, "continue_search", broken)
    await search_followup.fire_due_followups(db_session_factory)

    bodies, _ = await _outbox(db_session_factory)
    assert bodies == [student_memory.ASKED_BEFORE_LINE]
    assert bodies != [grounding.HONEST_UNCERTAIN]


async def test_a_first_ask_keeps_the_generic_line(
    db_session_factory, identities, monkeypatch
):
    await _queue(
        db_session_factory, identities, attempts=search_followup.MAX_ROUNDS - 1
    )

    async def broken(self, **_kwargs):
        raise RuntimeError("the search backend is down")

    monkeypatch.setattr(drafting_module.BrainService, "continue_search", broken)
    await search_followup.fire_due_followups(db_session_factory)

    bodies, _ = await _outbox(db_session_factory)
    assert bodies == [grounding.HONEST_UNCERTAIN]
