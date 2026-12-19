"""The report's findings, held down in code.

Each test names the complaint it prevents, so a future change that brings the
behaviour back fails here first.
"""

import pytest
import pytest_asyncio

from app.brain import grounding
from app.brain import drafting as drafting_module
from app.brain.drafting import BrainService, MEDIA_NOTICES
from app.brain.prompts import parse_facts

from tests.test_brain_drafting import (
    ScriptedClient,
    account_for,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector


async def _draft(service, identities, text, message_id):
    return await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text=text,
        provider_message_id=message_id,
    )


async def test_a_greeting_is_answered_in_code_not_by_the_model(
    db_session, identities
):
    """«السلام عليكم» used to come back with an offer to explain greetings."""
    await seed_connector(db_session, identities)
    client = ScriptedClient()  # any model call raises
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await _draft(service, identities, "السلام عليكم", "wamid.GREET1")

    assert client.calls == []
    assert "وعليكم السلام" in result["reply"]
    assert "أصل التحية" not in result["reply"]


async def test_a_photo_gets_an_honest_line_and_no_memory_claim(
    db_session, identities
):
    """KEMET used to answer an unseen photo as if it had looked at it."""
    await seed_connector(db_session, identities)
    client = ScriptedClient()
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await _draft(service, identities, "[بعت صورة]", "wamid.IMG1")

    assert client.calls == []
    assert result["reply"] == MEDIA_NOTICES["[بعت صورة]"]
    assert "حفظت" not in result["reply"]


async def test_a_voice_label_is_never_answered_as_if_it_were_speech(
    db_session, identities
):
    """A failed transcription used to produce «حفظتها: بعت رسالة صوتية»."""
    await seed_connector(db_session, identities)
    client = ScriptedClient()
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await _draft(service, identities, "[بعت رسالة صوتية]", "wamid.VOICE1")

    assert client.calls == []
    assert result["reply"] == MEDIA_NOTICES["[بعت رسالة صوتية]"]


async def test_an_invented_price_never_reaches_the_draft(
    db_session, identities, monkeypatch
):
    """The price that started all this: 49 EGP that no source said."""
    await seed_connector(db_session, identities)

    monkeypatch.setattr(
        drafting_module.web_search, "looks_like_question", lambda text: True
    )

    client = ScriptedClient("سعر الاشتراك في مصر تقريبًا 49 جنيه في الشهر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await _draft(
        service, identities, "بكام اشتراك يوتيوب بريميوم؟", "wamid.PRICE1"
    )

    assert "49" not in result["reply"]
    assert result["reply"] == grounding.HONEST_UNCERTAIN


async def test_a_number_the_person_wrote_is_kept(
    db_session, identities, monkeypatch
):
    """The guard must not eat a number that came from him."""
    await seed_connector(db_session, identities)

    monkeypatch.setattr(
        drafting_module.web_search, "looks_like_question", lambda text: True
    )

    client = ScriptedClient("خد بالك من امتحانك يوم 8 ديسمبر، وابدأ مراجعة من بدري.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await _draft(
        service, identities, "امتحاني يوم 8 ديسمبر وأنا قلقان منه", "wamid.EIGHT1"
    )

    assert "8" in result["reply"]


async def test_a_whole_program_is_cut_to_one_step(db_session, identities):
    """He asked for one step at a time; the model hands over the program."""
    await seed_connector(db_session, identities)
    program = "\n".join(f"print({number})" for number in range(1, 26))
    client = ScriptedClient(program)
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await _draft(
        service, identities, "اكتبلي كود بايثون يجمع رقمين", "wamid.CODE1"
    )

    assert "جرب ده الأول" in result["reply"]
    assert result["reply"].count("print(") <= 10


def test_an_invented_fact_never_enters_memory():
    """«شغال على كيمياء وأحياء» was extracted from a message about physics."""
    answer = (
        "بيدرس فيزياء كل يوم الساعة 8 بالليل\n"
        "شغال على كيمياء وأحياء عشان يخلص الفصول اللي وراه"
    )
    facts = parse_facts(
        answer, source_text="احفظ ده: أنا بذاكر فيزياء كل يوم الساعة 8 بالليل"
    )

    assert facts == ["بيدرس فيزياء كل يوم الساعة 8 بالليل"]
