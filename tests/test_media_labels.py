"""Every media label the webhooks can produce is answered in code.

The report's complaint: KEMET answered a photo it never saw ("وصلت الصورة،
شكرًا") and called an unclear voice note "محفوظة". The fix is a label plus a
notice decided in drafting.py, so the model never sees media. These tests hold
the join between the three files: if a webhook starts sending a label the
brain does not know, the label reaches the model as if it were speech and the
old behaviour comes back.
"""

import re

import pytest

from app.brain import grounding
from app.brain.drafting import BrainService, MEDIA_LABELS, MEDIA_NOTICES
from app.telegram_webhook import TELEGRAM_MEDIA_LABELS
from app.whatsapp_webhook import INBOUND_MEDIA_LABELS

from tests.test_brain_drafting import (  # noqa: F401  (fixtures)
    ScriptedClient,
    account_for,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector


def test_every_label_the_brain_knows_has_a_notice():
    assert set(MEDIA_LABELS) == set(MEDIA_NOTICES)
    for label, notice in MEDIA_NOTICES.items():
        assert notice.strip(), f"{label} has an empty notice"


def test_the_telegram_labels_are_all_ones_the_brain_answers_honestly():
    assert TELEGRAM_MEDIA_LABELS, "telegram maps no media kind to a label"
    for kind, label in TELEGRAM_MEDIA_LABELS.items():
        assert label in MEDIA_NOTICES, f"telegram {kind} -> {label} has no notice"


def test_the_whatsapp_labels_are_all_ones_the_brain_answers_honestly():
    assert INBOUND_MEDIA_LABELS, "whatsapp maps no media type to a label"
    for kind, label in INBOUND_MEDIA_LABELS.items():
        assert label in MEDIA_NOTICES, f"whatsapp {kind} -> {label} has no notice"


def test_no_notice_states_a_number():
    """The notices are the one reply the number guard never inspects, so they
    must not claim a number in the first place."""
    for label, notice in MEDIA_NOTICES.items():
        assert not re.search(r"[0-9٠-٩]", notice), f"{label} states a digit"
        assert grounding.word_numbers_in(notice) == [], f"{label} states a number"


def test_no_notice_claims_it_saw_or_heard_the_media():
    seen = ("شوفت", "شفته", "قرأت", "قرأته", "سمعت", "سمعته", "شفتها")
    for label, notice in MEDIA_NOTICES.items():
        assert not any(word in notice for word in seen), f"{label} claims it saw it"


@pytest.mark.parametrize("label", MEDIA_LABELS)
async def test_a_media_label_gets_the_notice_and_no_model_call(
    db_session, identities, label
):
    await seed_connector(db_session, identities)
    client = ScriptedClient()  # any model call raises
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text=label,
        provider_message_id=f"wamid.LABEL.{abs(hash(label))}",
    )

    assert client.calls == []
    assert result["reply"] == MEDIA_NOTICES[label]
    assert "error" not in result
