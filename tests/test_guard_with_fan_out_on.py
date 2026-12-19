"""The reply guard with the unified-channel fan-out switched on.

The switch decides how many channels a reply is drafted for, not what the
reply says. These tests hold that: the guard lives in _ask, so an invented
number still never reaches a draft, and the media and greeting branches run
before the unified turn, so a photo is answered honestly on one surface
instead of being handed to the model as if it were speech.
"""

import pytest

from app.brain import drafting as drafting_module
from app.brain import grounding
from app.brain.drafting import BrainService, MEDIA_NOTICES

from tests.test_unified_channels import (
    ScriptedClient,
    brain_settings,
    db_session,  # noqa: F401  (fixture)
    owner_id,  # noqa: F401  (fixture)
    outbox_rows,
    seed_person,
)


def _account(channels, provider="telegram"):
    return {
        "id": channels[provider]["account_id"],
        "owner_id": channels[provider].get("owner_id"),
        "provider": provider,
    }


async def _draft(service, channels, text, message_id, provider="telegram"):
    account = {
        "id": channels[provider]["account_id"],
        "provider": provider,
        "owner_id": channels[provider]["owner_id"],
    }
    return await service.draft_for_inbound(
        account=account,
        recipient_id=channels[provider]["recipient_id"],
        inbound_text=text,
        provider_message_id=message_id,
        provider=provider,
    )


async def test_an_invented_price_never_reaches_a_fanned_out_draft(
    db_session, owner_id, monkeypatch
):
    channels = await seed_person(db_session, owner_id)
    for channel in channels.values():
        channel["owner_id"] = owner_id

    async def no_results(text, **_kwargs):
        return drafting_module.web_search.SearchOutcome("empty", [], providers=["stubbed"])

    monkeypatch.setattr(
        drafting_module.web_search, "looks_like_question", lambda text: True
    )
    monkeypatch.setattr(drafting_module.web_search, "search_outcome", no_results)

    client = ScriptedClient("سعر الاشتراك خمسين جنيه في الشهر.")
    service = BrainService(
        db_session, settings=brain_settings(unified_channels=True), client=client
    )

    result = await _draft(service, channels, "بكام اشتراك يوتيوب بريميوم؟", "wamid.FAN1")

    assert "خمسين" not in result["reply"]
    assert result["reply"] == grounding.HONEST_UNCERTAIN

    rows = await outbox_rows(db_session, owner_id)
    assert rows, "the fan-out drafted nothing"
    for row in rows:
        assert "خمسين" not in (row["body"] or "")


async def test_a_photo_is_answered_honestly_with_the_fan_out_on(
    db_session, owner_id
):
    channels = await seed_person(db_session, owner_id)
    for channel in channels.values():
        channel["owner_id"] = owner_id

    client = ScriptedClient()  # any model call raises
    service = BrainService(
        db_session, settings=brain_settings(unified_channels=True), client=client
    )

    result = await _draft(service, channels, "[بعت صورة]", "wamid.FAN2")

    assert client.calls == []
    assert result["reply"] == MEDIA_NOTICES["[بعت صورة]"]

    rows = await outbox_rows(db_session, owner_id)
    assert len(rows) == 1, "a photo must not be fanned out as if it were a question"
    assert rows[0]["body"] == MEDIA_NOTICES["[بعت صورة]"]


async def test_a_greeting_is_answered_in_code_with_the_fan_out_on(
    db_session, owner_id
):
    channels = await seed_person(db_session, owner_id)
    for channel in channels.values():
        channel["owner_id"] = owner_id

    client = ScriptedClient()
    service = BrainService(
        db_session, settings=brain_settings(unified_channels=True), client=client
    )

    result = await _draft(service, channels, "السلام عليكم", "wamid.FAN3")

    assert client.calls == []
    assert "وعليكم السلام" in result["reply"]
