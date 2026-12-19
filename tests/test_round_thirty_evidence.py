"""Round thirty: the answer path reads the conversation, not one message.

He writes in follow-ups. «بكام اشتراك أنغامي؟» and then «وكام للعائلة؟». The
second message names no product, so on batch twenty-nine the search layer
searched the fragment «كام للعائلة», nothing was accepted, and the figure the
model wrote was stripped — he got the stall although the subject was one
message back.

What this batch changes is only what gets searched and which subject the gate
is told about. The figure ownership rules from batch twenty-nine and the
three-tier source rule are untouched, so:

  * a resolved question whose sources are thin still ends on the honest line;
  * a resolved question that names one product cannot carry another product's
    figure, because the composed question names the product the gate matches;
  * a question that names its own subject is searched exactly as he wrote it.

The fail-first line is the first two tests: on the deployed batch twenty-nine
the figure is stripped and the reply carries no number, and on this build the
same turn answers 59 with its source.
"""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import text

from app import web_search
from app.brain.drafting import BrainService
from app.memory_repository import MemoryRepository

from tests.test_brain_drafting import ScriptedClient, account_for, brain_settings
from tests.test_integration_outbox_flow import seed_connector


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


ANGHAMI_PRICE = "بكام اشتراك أنغامي؟"
FOLLOW_UP = "وكام للعائلة؟"
FAMILY_SENTENCE = "اشتراك أنغامي للعائلة 59 جنيه في الشهر."
SHAHID_FAMILY = "اشتراك شاهد للعائلة 59 جنيه في الشهر."


async def _earlier_inbound(session, identities, body, minutes=10):
    await session.execute(
        text(
            """
            INSERT INTO public.kemet_inbound_messages (
                owner_id, connector_account_id, recipient_id, provider,
                provider_message_id, message_kind, body, created_at
            )
            VALUES (
                :owner_id, :account_id, :recipient_id, 'whatsapp',
                :message_id, 'text', :body, NOW() - make_interval(mins => :mins)
            )
            """
        ),
        {
            "owner_id": identities["owner_id"],
            "account_id": identities["account_id"],
            "recipient_id": identities["recipient_id"],
            "message_id": f"wamid.SEED{uuid.uuid4().hex[:8].upper()}",
            "body": body,
            "mins": minutes,
        },
    )
    await session.commit()


def _pair(sentence):
    """Two independent snippets that agree on tier, period and amount."""
    return [
        {"title": "", "url": "https://a.example/1", "snippet": sentence},
        {"title": "", "url": "https://b.example/2", "snippet": sentence + " حسب الموقع"},
    ]


def _answering_search(monkeypatch, sentence, calls, *, only_for=None):
    """A search that answers with `sentence` when the query names the subject."""

    async def fake_search(query, **_kwargs):
        calls.append(query)
        if only_for is not None and only_for not in query:
            return web_search.SearchOutcome("empty", [], providers=["stubbed"])
        return web_search.SearchOutcome(
            "ok", _pair(sentence), providers=["stubbed"]
        )

    monkeypatch.setattr(web_search, "search_outcome", fake_search)


async def _reply(service, identities, text, tag):
    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text=text,
        provider_message_id=f"wamid.R30{tag}",
    )
    return result.get("reply") or ""


# --- the fail-first line --------------------------------------------------


async def test_a_follow_up_is_searched_with_the_subject_it_leaves_out(
    db_session, identities, monkeypatch
):
    """DEFECT on batch 29: «وكام للعائلة؟» searched as a fragment, figure stripped."""
    await seed_connector(db_session, identities)
    await _earlier_inbound(db_session, identities, ANGHAMI_PRICE)

    calls = []
    _answering_search(monkeypatch, FAMILY_SENTENCE, calls, only_for="أنغامي")

    client = ScriptedClient("اشتراك أنغامي للعائلة 59 جنيه في الشهر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    reply = await _reply(service, identities, FOLLOW_UP, "A")

    assert calls, "the follow-up reached the search layer"
    assert "59" in reply, reply
    assert "a.example" in reply or "b.example" in reply, reply


async def test_a_bare_price_question_with_no_subject_asks_instead_of_stalling(
    db_session, identities, monkeypatch
):
    """DEFECT on batch 29: «بكام؟» with nothing to attach it to got the stall."""
    await seed_connector(db_session, identities)

    calls = []
    _answering_search(monkeypatch, FAMILY_SENTENCE, calls)

    client = ScriptedClient("مش عارف السعر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    reply = await _reply(service, identities, "بكام؟", "B")

    assert "اسمها" in reply, reply


# --- the dangerous direction: resolving must not widen the gate -----------


async def test_a_resolved_follow_up_answers_like_the_question_typed_out(
    db_session, identities, monkeypatch
):
    """Resolution is transparent, including when the sources do not fit.

    Whatever the gate does with «بكام اشتراك أنغامي للعائلة؟» asked in full, it
    has to do with the same question reached through a follow-up. Here the
    sources price Shahid, so the honest answer is a refusal, and the follow-up
    must refuse in exactly the same words.
    """
    await seed_connector(db_session, identities)
    await _earlier_inbound(db_session, identities, ANGHAMI_PRICE)

    calls = []
    _answering_search(monkeypatch, SHAHID_FAMILY, calls)

    client = ScriptedClient(
        "اشتراك أنغامي للعائلة 59 جنيه في الشهر.",
        "اشتراك أنغامي للعائلة 59 جنيه في الشهر.",
    )
    service = BrainService(db_session, settings=brain_settings(), client=client)
    from_follow_up = await _reply(service, identities, FOLLOW_UP, "C1")

    # The same conversation, with the same question typed out in full. A
    # question that names its own subject is never rewritten, so the second
    # turn is the control the first one has to match.
    asked_in_full = await _reply(
        service, identities, "بكام اشتراك أنغامي للعائلة؟", "C2"
    )

    assert from_follow_up == asked_in_full, (from_follow_up, asked_in_full)


async def test_a_resolved_question_with_one_source_still_stalls(
    db_session, identities, monkeypatch
):
    """One secondary snippet is not the price, however well it matches."""
    await seed_connector(db_session, identities)
    await _earlier_inbound(db_session, identities, ANGHAMI_PRICE)

    calls = []

    async def one_source(query, **_kwargs):
        calls.append(query)
        return web_search.SearchOutcome(
            "ok",
            [{"title": "", "url": "https://a.example/1", "snippet": FAMILY_SENTENCE}],
            providers=["stubbed"],
        )

    monkeypatch.setattr(web_search, "search_outcome", one_source)

    client = ScriptedClient("اشتراك أنغامي للعائلة 59 جنيه في الشهر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    reply = await _reply(service, identities, FOLLOW_UP, "D")

    assert "59" not in reply, reply


# --- a refusal is not a draft to rebuild ----------------------------------


async def test_a_refused_figure_is_not_rebuilt_from_the_same_sources(
    db_session, identities, monkeypatch
):
    """DEFECT on batch 29, found while building this: the ledger refused the
    claim and the composer wrote it anyway from the sources it had refused.

    He asks about Anghami's family plan, the results carry only a Shahid
    family sentence, so the figure belongs to another product and the ledger
    refuses it. Before this batch the reply was rebuilt from the same accepted
    sentence and went out as «اشتراك شاهد للعائلة 59 جنيه ... (المصادر: ...)».
    """
    await seed_connector(db_session, identities)

    calls = []
    _answering_search(monkeypatch, SHAHID_FAMILY, calls)

    client = ScriptedClient("اشتراك أنغامي للعائلة 59 جنيه في الشهر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    reply = await _reply(service, identities, "بكام اشتراك أنغامي للعائلة؟", "H")

    assert "59" not in reply, reply


async def test_a_reply_with_no_figure_is_still_built_from_the_sources(
    db_session, identities, monkeypatch
):
    """The composer still answers: only a refused figure loses its rebuild."""
    await seed_connector(db_session, identities)

    calls = []
    _answering_search(monkeypatch, FAMILY_SENTENCE, calls)

    client = ScriptedClient("تمام، لقيت السعر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    reply = await _reply(service, identities, "بكام اشتراك أنغامي للعائلة؟", "I")

    assert "59" in reply, reply


# --- nothing that answers today may change --------------------------------


async def test_a_question_that_names_its_own_subject_is_not_rewritten(
    db_session, identities, monkeypatch
):
    """A full question is searched exactly as he wrote it, history or not."""
    await seed_connector(db_session, identities)
    await _earlier_inbound(db_session, identities, ANGHAMI_PRICE)

    calls = []
    _answering_search(monkeypatch, SHAHID_FAMILY, calls)

    client = ScriptedClient("اشتراك شاهد للعائلة 59 جنيه في الشهر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    asked = "بكام اشتراك شاهد للعائلة؟"
    reply = await _reply(service, identities, asked, "E")

    assert calls == [asked], calls
    assert "59" in reply, reply


async def test_a_long_question_with_no_product_name_is_not_a_follow_up(
    db_session, identities, monkeypatch
):
    """Length is the guard: a sentence that carries its own subject keeps it."""
    await seed_connector(db_session, identities)
    await _earlier_inbound(db_session, identities, ANGHAMI_PRICE)

    calls = []
    _answering_search(monkeypatch, FAMILY_SENTENCE, calls)

    client = ScriptedClient("تمام، هدور وأقولك.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    asked = "عايز أعرف السعر بتاع الاشتراك اللي كلمتك عنه امبارح بالظبط"
    await _reply(service, identities, asked, "F")

    assert calls == [asked], calls


# --- the memory search gets the same normalised question ------------------


async def test_the_memory_search_gets_the_resolved_question(
    db_session, identities, monkeypatch
):
    """DEFECT on batch 29: memory keyed on the fragment, so his own facts missed."""
    await seed_connector(db_session, identities)
    await _earlier_inbound(db_session, identities, ANGHAMI_PRICE)

    calls = []
    _answering_search(monkeypatch, FAMILY_SENTENCE, calls)

    seen = []
    original = MemoryRepository.search

    async def recording_search(self, **kwargs):
        seen.append(kwargs.get("query"))
        return await original(self, **kwargs)

    monkeypatch.setattr(MemoryRepository, "search", recording_search)

    client = ScriptedClient("اشتراك أنغامي للعائلة 59 جنيه في الشهر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    await _reply(service, identities, FOLLOW_UP, "G")

    assert seen, "memory was searched"
    assert any("أنغامي" in (query or "") for query in seen), seen


# --- the resolver on its own ----------------------------------------------


def test_the_resolver_leaves_a_full_question_alone():
    from app.brain import followup

    resolved = followup.resolve("بكام اشتراك شاهد؟", ())
    assert resolved.question == "بكام اشتراك شاهد؟"
    assert resolved.subject is None
    assert resolved.asks_back is False


def test_the_resolver_carries_the_last_named_subject():
    from app.brain import followup

    history = (
        {"direction": "inbound", "text": ANGHAMI_PRICE},
    )
    resolved = followup.resolve(FOLLOW_UP, history)
    assert resolved.subject == "أنغامي"
    assert "أنغامي" in resolved.question
    assert "للعايله" in resolved.question  # tokens() folds the hamza
    # The ask word he repeated is not carried into the question the gate reads.
    assert "وكام" not in resolved.question


def test_a_message_carrying_content_of_its_own_never_inherits_the_anchor():
    """The successor to the batch-30 pin, which asked for more than it meant.

    That pin said «وطب لو دفعت سنة؟» must resolve to itself, and it was true
    only while a condition was not a class: it encoded the absence of the
    feature. What it was standing in for is narrower and still holds - a
    message carrying content the classes do not hold must never silently take
    the anchor's product. «مع صاحبي» is that content, so this message may pass
    through or ask back, and it may never compose the anchor's question.
    """
    from app.brain import followup

    history = ({"direction": "inbound", "text": ANGHAMI_PRICE},)
    body = "وطب لو دفعت مع صاحبي؟"
    resolved = followup.resolve(body, history)
    assert resolved.asks_back is True or resolved.question == body
    if not resolved.asks_back:
        assert resolved.subject is None
    assert resolved.question != "بكام اشتراك أنغامي"


def test_a_condition_travels_into_the_question_it_belongs_to():
    """The positive half: the shape the old pin blocked is now the feature.

    «لو دفعت سنة» is a condition, not a subject, so the question is the
    anchor's with the period he added - and the verb that framed it stays out.
    """
    from app.brain import followup

    history = ({"direction": "inbound", "text": ANGHAMI_PRICE},)
    resolved = followup.resolve("وطب لو دفعت سنة؟", history)
    assert resolved.subject is not None
    assert "سنه" in resolved.question
    assert "دفعت" not in resolved.question


def test_an_unknown_brand_never_inherits_the_last_subject():
    """The alias table decides what the gate recognises, not what he may ask.

    «توليت» is in no table, so a resolver keyed on the table treats it as a
    follow-up and hands him Anghami's price with a citation. This is the
    worst answer the system can give, so it is pinned here as well.
    """
    from app.brain import followup

    history = ({"direction": "inbound", "text": ANGHAMI_PRICE},)
    for message in ("بكام اشتراك توليت؟", "بكام اشتراك مايسترو؟"):
        resolved = followup.resolve(message, history)
        assert resolved.question == message
        assert resolved.subject is None


def test_the_resolver_asks_back_only_when_the_subject_is_nowhere():
    from app.brain import followup

    resolved = followup.resolve("بكام؟", ())
    assert resolved.asks_back is True
    assert resolved.question == "بكام؟"


# The two rules that are not coverage: a question naming two periods, and a
# bare payment word next to the plan it does not describe.

from app.brain import followup as _followup
from app.brain.drafting import BrainService as _BrainService
from tests.test_brain_drafting import ScriptedClient as _ScriptedClient
from tests.test_brain_drafting import brain_settings as _brain_settings
from tests.test_integration_outbox_flow import seed_connector as _seed_connector

_TWO_PERIOD_SENTENCE = "اشتراك أنغامي 59 جنيه في الشهر."


def test_a_question_naming_two_periods_asks_which_one():
    result = _followup.resolve("وكام في الشهر ولا في السنة؟", [])
    assert result.asks_back is True
    assert result.ask == _followup.ASK_WHICH_PERIOD
    assert result.subject is None


def test_a_bare_payment_word_is_machinery_but_a_plan_after_it_is_a_new_question():
    assert _followup.is_followup("وكام كاش؟") is True
    assert _followup.is_followup("وكام على فودافون كاش؟") is True
    assert _followup.is_followup("بكام اشتراك فودافون؟") is False


async def test_a_two_period_follow_up_asks_which_period(
    db_session, identities, monkeypatch
):
    await _seed_connector(db_session, identities)
    await _earlier_inbound(db_session, identities, "بكام اشتراك أنغامي؟")
    calls = []
    _answering_search(monkeypatch, _TWO_PERIOD_SENTENCE, calls)
    client = _ScriptedClient("تمام.")
    service = _BrainService(db_session, settings=_brain_settings(), client=client)
    reply = await _reply(service, identities, "وكام في الشهر ولا في السنة؟", "PERIOD1")
    assert _followup.ASK_WHICH_PERIOD in reply, reply
    assert "59" not in reply, reply


# /health has to name the build: a health check without a commit makes every
# deploy a matter of trust.

import asyncio as _asyncio

from app.main import health as _health


def test_health_names_the_commit_it_was_built_from(monkeypatch):
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", "abc123def4567890abc123def4567890abc12345")
    payload = _asyncio.run(_health())
    assert payload["commit"] == "abc123def4567890abc123def4567890abc12345"


def test_health_says_unknown_rather_than_guessing_a_commit(monkeypatch):
    for name in ("KEMET_BUILD_COMMIT", "RAILWAY_GIT_COMMIT_SHA", "GIT_COMMIT", "SOURCE_VERSION"):
        monkeypatch.delenv(name, raising=False)
    assert _asyncio.run(_health())["commit"] == "unknown"


def test_the_platform_commit_wins_over_a_hand_set_override(monkeypatch):
    """Railway attests the commit it built; an override must not outrank it.

    A stale dashboard variable would otherwise report a sha the platform never
    built, while the true one sits unread in the environment.
    """
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", "platformsha0000000")
    monkeypatch.setenv("KEMET_BUILD_COMMIT", "overridesh0000000")
    payload = _asyncio.run(_health())
    assert payload["commit"] == "platformsha0000000"
    assert payload["build"] == {
        "platform": "platformsha0000000",
        "override": "overridesh0000000",
    }
