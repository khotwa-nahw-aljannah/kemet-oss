"""Batch 46: the two benediction greetings are greetings.

42g made a bare greeting mean a message with nothing after the greeting, and
that is right. But «السلام عليكم ورحمة الله وبركاته» then stopped being a
greeting at all: it cost a model call, and if the model stayed silent the
fallback told him «مفهمتش قصدك» for an empty greeting.
"""

import pytest

from app.brain import drafting as drafting_module
from app.brain.drafting import BrainService

from tests.test_brain_drafting import (
    ScriptedClient,
    account_for,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector


BENEDICTIONS = (
    "السلام عليكم ورحمة الله وبركاته",
    "السلام عليكم ورحمة الله",
)


def test_the_two_benediction_greetings_are_greetings():
    for text in BENEDICTIONS:
        assert drafting_module._looks_like_greeting(text) is True, text


def test_a_question_after_the_benediction_is_still_not_a_greeting():
    assert (
        drafting_module._looks_like_greeting(
            "السلام عليكم ورحمة الله، الاشتراك بكام؟"
        )
        is False
    )


@pytest.mark.asyncio
async def test_a_benediction_greeting_is_answered_in_code(db_session, identities):
    await seed_connector(db_session, identities)
    client = ScriptedClient()  # any model call raises
    service = BrainService(db_session, settings=brain_settings(), client=client)

    for index, text in enumerate(BENEDICTIONS):
        result = await service.draft_for_inbound(
            account=account_for(identities),
            recipient_id=identities["recipient_id"],
            inbound_text=text,
            provider_message_id=f"wamid.GB{index}",
        )
        assert client.calls == [], text
        assert "وعليكم السلام" in result["reply"], text
        assert "مفهمتش" not in result["reply"], text
