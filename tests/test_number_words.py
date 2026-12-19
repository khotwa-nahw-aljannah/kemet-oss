"""Numbers written as words, next to a unit, are the same claim as digits.

The report's complaint was a price invented in digits. He writes and reads
prices in words («خمسين جنيه»), so the guard covers both spellings, and only
the unit-adjacent form: ordinary speech («واحد صاحبي», «في يوم من الأيام»)
must never be treated as a claim.
"""

from app.brain import grounding

from tests.test_brain_drafting import (  # noqa: F401  (fixtures)
    ScriptedClient,
    account_for,
    brain_settings,
    db_session,
    identities,
)
from tests.test_integration_outbox_flow import seed_connector


def _strip(reply, *sources):
    return grounding.strip_unsupported_word_numbers(reply, list(sources))


def test_an_invented_price_in_words_is_dropped():
    cleaned, removed = _strip("الاشتراك خمسين جنيه في الشهر.", "بكام الاشتراك؟")
    assert removed == ["خمسين"]
    assert cleaned == ""


def test_an_invented_price_in_thousands_is_dropped():
    cleaned, removed = _strip("اللابتوب ده ألفين جنيه.", "عندك لابتوب؟")
    assert removed == ["ألفين"]
    assert cleaned == ""


def test_a_compound_price_is_dropped_by_its_word():
    """«مية وخمسين جنيه»: the unit follows خمسين, and that is the claim."""
    cleaned, removed = _strip("الاشتراك مية وخمسين جنيه.", "بكام الاشتراك؟")
    assert "خمسين" in removed
    assert cleaned == ""


def test_minutes_in_words_are_a_claim_too():
    cleaned, removed = _strip("المشوار تسعين دقيقة.", "المشوار بياخد قد إيه؟")
    assert removed == ["تسعين"]
    assert cleaned == ""


def test_a_word_backed_by_the_digits_in_a_source_is_kept():
    cleaned, removed = _strip(
        "الاشتراك خمسين جنيه في الشهر.",
        "بكام الاشتراك؟",
        "- YouTube Premium Egypt: 50 EGP / month",
    )
    assert removed == []
    assert cleaned == "الاشتراك خمسين جنيه في الشهر."


def test_a_word_backed_by_the_same_word_in_a_source_is_kept():
    cleaned, removed = _strip("أيوه، خمسين جنيه.", "هو بخمسين جنيه؟")
    assert removed == []
    assert cleaned == "أيوه، خمسين جنيه."


def test_a_word_backed_by_thousands_digits_is_kept():
    cleaned, removed = _strip("ألفين جنيه.", "السعر؟", "- 2000 EGP")
    assert removed == []


def test_a_number_word_without_a_unit_is_not_a_claim():
    """Batch 42 changed this by ruling: a page or lesson reference is the hard
    tier, so «الصفحة عشرين» is a claim even with no unit after it. A bare
    count with nothing around it is still not one."""
    cleaned, removed = _strip("الرقم اللي في الصفحة عشرين.", "إيه الرقم؟")
    assert removed == ["عشرين"]
    assert cleaned == ""
    cleaned, removed = _strip("في تلات حاجات لازم تعملها.", "اعمل ايه؟")
    assert removed == []
    # the shape the test was written for: a bare number word with no unit, no
    # page reference and no grade is still not a claim
    cleaned, removed = _strip("الرقم اللي قلته عشرين.", "إيه الرقم؟")
    assert removed == []
    assert cleaned == "الرقم اللي قلته عشرين."


def test_ordinary_speech_around_a_unit_word_is_not_a_claim():
    cleaned, removed = _strip(
        "في يوم من الأيام هنسافر. واحد صاحبي قال لي كده.",
        "عامل إيه؟",
    )
    assert removed == []
    assert cleaned == "في يوم من الأيام هنسافر. واحد صاحبي قال لي كده."


def test_only_the_sentence_with_the_word_goes():
    cleaned, removed = _strip(
        "أهلا يا أحمد. الاشتراك خمسين جنيه. تحب أدور على السعر؟",
        "بكام الاشتراك؟",
    )
    assert removed == ["خمسين"]
    assert cleaned == "أهلا يا أحمد. تحب أدور على السعر؟"


def test_the_guard_reports_the_same_words_it_would_strip():
    sources = ["بكام الاشتراك؟"]
    reply = "الاشتراك خمسين جنيه."
    assert grounding.unsupported_word_numbers(reply, sources) == ["خمسين"]


async def test_an_invented_price_in_words_never_reaches_the_draft(
    db_session, identities, monkeypatch
):
    """Same finding as the digits test, in the spelling he actually uses."""
    from app.brain import drafting as drafting_module
    from app.brain.drafting import BrainService

    await seed_connector(db_session, identities)

    monkeypatch.setattr(
        drafting_module.web_search, "looks_like_question", lambda text: True
    )

    client = ScriptedClient("سعر الاشتراك في مصر خمسين جنيه في الشهر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.WORDPRICE1",
    )

    assert "خمسين" not in result["reply"]
    assert result["reply"] == grounding.HONEST_UNCERTAIN
