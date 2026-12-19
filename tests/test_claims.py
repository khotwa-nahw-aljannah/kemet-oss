"""The embellished memory sentence, dropped at the reply."""

from app.brain import claims
from app.brain import drafting as drafting_module
from app.brain.drafting import BrainService
from app.memory_repository import MemoryRepository

from tests.test_brain_drafting import (
    ScriptedClient,
    account_for,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector

MEMORY = "أنا بذاكر فيزياء كل يوم الساعة 8 بالليل"
INBOUND = "فاكرة أنا بذاكر إيه؟"
EMBELLISHED = (
    "يا أحمد، انت بتذاكر فيزياء كل يوم الساعة 8 بالليل، "
    "وكمان شغال على كيمياء وأحياء عشان تخلص الفصول اللي ورايا."
)


def test_the_bolted_on_claim_is_dropped():
    cleaned, removed = claims.strip_unsupported_claims(
        EMBELLISHED, [INBOUND, MEMORY, "أحمد"]
    )

    assert "كيمياء" not in cleaned
    assert "فيزياء" in cleaned
    assert "كيمياء" in removed


def test_a_plain_sentence_about_him_survives():
    reply = "انت بتذاكر فيزياء كل يوم الساعة 8 بالليل."
    cleaned, removed = claims.strip_unsupported_claims(reply, [INBOUND, MEMORY, "أحمد"])

    assert removed == []
    assert cleaned == reply


def test_an_additive_clause_that_is_not_about_him_survives():
    reply = "تمام. وكمان لو عايز جدول، قوللي."
    cleaned, removed = claims.strip_unsupported_claims(reply, [INBOUND, MEMORY])

    assert removed == []
    assert cleaned == reply


async def test_the_reply_never_keeps_the_invented_subjects(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    async def fake_search(self, **kwargs):
        return [{"content": MEMORY, "memory_type": "fact"}]

    monkeypatch.setattr(MemoryRepository, "search", fake_search)
    monkeypatch.setattr(
        drafting_module.web_search, "looks_like_question", lambda text: False
    )

    client = ScriptedClient(EMBELLISHED)
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text=INBOUND,
        provider_message_id="wamid.MEM1",
    )

    assert "كيمياء" not in result["reply"]
    assert "فيزياء" in result["reply"]
