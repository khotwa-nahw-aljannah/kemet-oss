"""Search is for facts that live outside the model.

Six of ten questions in the comparison came back "دورت وملقيتش مصدر واضح",
including an afternoon plan, an apology message and 2500 minus 37 percent —
none of which needed a search at all.
"""

from app import web_search

from tests.test_brain_drafting import (  # noqa: F401  (fixtures)
    brain_settings,
    db_session,
    identities,
)


def test_a_leisure_question_does_not_search():
    assert web_search.needs_search("اعمل ايه في وقت فراغي بعد الضهر؟") is False


def test_a_writing_request_does_not_search():
    assert web_search.needs_search("اكتبلي رسالة اعتذار لصاحبي") is False


def test_arithmetic_does_not_search():
    assert web_search.needs_search("2500 ناقص 37% كام؟") is False


def test_a_price_still_searches():
    assert web_search.needs_search("سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟") is True


def test_news_still_searches():
    assert web_search.needs_search("اخبار مصر النهاردة ايه؟") is True


def test_arithmetic_is_recognised_with_word_operators():
    assert web_search.is_arithmetic("2500 ناقص 37% كام؟") is True
    assert web_search.is_arithmetic("سعر لابتوب في مصر") is False


async def test_arithmetic_is_not_weighed_against_sources(db_session, identities, monkeypatch):
    """الرقم المحسوب مش لازم يبقى ليه مصدر في دفتر الأدلة."""
    from app.brain import claim_ledger, drafting as drafting_module
    from app.brain.drafting import BrainService
    from tests.test_brain_drafting import ScriptedClient, account_for, brain_settings

    calls = []

    async def spy(*args, **kwargs):
        calls.append(kwargs.get("question"))
        return kwargs.get("reply")

    monkeypatch.setattr(claim_ledger, "settle", spy)
    client = ScriptedClient("٢٥٠٠ ناقص ٣٧٪ يساوي ١٥٧٥.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="2500 ناقص 37% كام؟",
        provider_message_id="wamid.ARITH1",
        provider="whatsapp",
    )

    assert calls == [], "الدفتر اتنده على سؤال حساب"
