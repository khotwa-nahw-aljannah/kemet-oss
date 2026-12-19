"""Batch 45: a greeting that carries a question reaches the normal path.

The canned greeting reply is for a message that is only a greeting. Measured
on the build before this batch: «السلام عليكم، الاشتراك بكام؟» came back as
«وعليكم السلام ورحمة الله. اتفضل، محتاج إيه؟» and the question was dropped.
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


CANNED_TAIL = "اتفضل، محتاج إيه؟"

CARRY_A_QUESTION = (
    "السلام عليكم، الاشتراك بكام؟",
    "أهلاً، عايز أعرف الباقة فيها إيه",
    "صباح الخير، ممكن تقولي السعر؟",
)


def test_a_greeting_that_carries_a_question_is_not_a_bare_greeting():
    assert drafting_module._looks_like_greeting("السلام عليكم") is True
    assert drafting_module._looks_like_greeting("أهلاً") is True
    assert drafting_module._looks_like_greeting("السلام عليكم!") is True
    for text in CARRY_A_QUESTION:
        assert drafting_module._looks_like_greeting(text) is False, text


@pytest.mark.asyncio
async def test_a_greeting_with_a_question_reaches_the_model(db_session, identities):
    await seed_connector(db_session, identities)
    client = ScriptedClient(*["أيوه، أقدر أساعدك في ده." for _ in CARRY_A_QUESTION])
    service = BrainService(db_session, settings=brain_settings(), client=client)

    for index, text in enumerate(CARRY_A_QUESTION):
        result = await service.draft_for_inbound(
            account=account_for(identities),
            recipient_id=identities["recipient_id"],
            inbound_text=text,
            provider_message_id=f"wamid.GQ{index}",
        )
        assert client.calls, f"the question never reached the model: {text}"
        assert CANNED_TAIL not in result["reply"], text


@pytest.mark.asyncio
async def test_a_bare_greeting_is_still_answered_in_code(db_session, identities):
    await seed_connector(db_session, identities)
    client = ScriptedClient()  # any model call raises
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="السلام عليكم",
        provider_message_id="wamid.GQbare",
    )

    assert client.calls == []
    assert "وعليكم السلام" in result["reply"]
    assert CANNED_TAIL in result["reply"]
