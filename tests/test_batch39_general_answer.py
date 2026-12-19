"""Batch 39: an ordinary answer is not cut for lacking a source.

The claim ledger recorded every factual sentence as a claim and cut the
unsourced ones, so «ايه الفرق بين السرعة والتسارع؟» got the model's correct
answer thrown away and «دورت وملقيتش حاجة…» in its place. Now an answer that
states no figure, no price, no date and names no product or company stands,
with one short line saying it is general knowledge. Everything else keeps the
strict rule exactly as before.

Evidence note: scripted model, search stubbed to return nothing.
"""

import pytest

from app import web_search
from app.brain import claim_ledger, grounding
from app.brain.drafting import BrainService
from tests.test_brain_drafting import ScriptedClient, brain_settings
from tests.test_round_thirty_evidence import _reply, db_session, identities
from tests.test_integration_outbox_flow import seed_connector

NOTE = "ده من معلوماتي العامة، مش من مصدر."


async def _ask(db_session, identities, monkeypatch, question, answer, snippets=None):
    await seed_connector(db_session, identities)

    async def fake_search(query, **_kwargs):
        return web_search.SearchOutcome("ok", snippets or [], providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)
    client = ScriptedClient(answer, answer, answer)
    service = BrainService(db_session, settings=brain_settings(), client=client)
    return await _reply(service, identities, question, "G")


@pytest.mark.parametrize(
    "question,answer",
    [
        (
            "ايه الفرق بين السرعة والتسارع؟",
            "السرعة هي معدل تغير المكان، والتسارع هو معدل تغير السرعة.",
        ),
        ("ينفع اتعلم برمجة لوحدي؟", "أيوه ينفع، ابدأ بلغة واحدة ومشروع صغير."),
        ("مين اخترع المصباح؟", "توماس إديسون طور المصباح العملي."),
    ],
)
async def test_an_ordinary_answer_stands_with_one_general_knowledge_line(
    db_session, identities, monkeypatch, question, answer
):
    reply = await _ask(db_session, identities, monkeypatch, question, answer)

    assert reply == f"{answer} {NOTE}", reply
    assert reply.count(NOTE) == 1
    assert grounding.HONEST_UNCERTAIN not in reply


async def test_the_line_is_said_once_when_the_same_reply_is_settled_twice(
    db_session, identities
):
    await seed_connector(db_session, identities)
    question = "ايه الفرق بين السرعة والتسارع؟"
    answer = "السرعة هي معدل تغير المكان، والتسارع هو معدل تغير السرعة."
    outs = []
    reply = answer
    for turn in ("turn-once-a", "turn-once-b"):
        reply = await claim_ledger.settle(
            db_session,
            owner_id=identities["owner_id"],
            turn_id=turn,
            surface="whatsapp",
            reply=reply,
            accepted=[],
            question=question,
        )
        outs.append(reply)
    assert outs[0] == f"{answer} {NOTE}"
    assert outs[1].count(NOTE) == 1, outs[1]


async def test_advice_that_was_never_cut_is_unchanged(
    db_session, identities, monkeypatch
):
    answer = "ابدأ بالقوانين الأساسية وحل مسائل قصيرة، وبعدين راجع أخطاءك."
    reply = await _ask(
        db_session, identities, monkeypatch, "ازاي اذاكر فيزياء لامتحان بكرة؟", answer
    )
    assert reply == answer


@pytest.mark.parametrize(
    "question,answer",
    [
        # a price: strict
        ("بكام اشتراك أنغامي؟", "اشتراك أنغامي تلاتين جنيه في الشهر."),
        # a date: strict
        ("امتى امتحان الفيزياء؟", "امتحان الفيزياء يوم الاحد الجاي."),
        # a number in the reply: strict
        ("ايه الفرق بين السرعة والتسارع؟", "التسارع بيساوي 9.8 متر في الثانية."),
        # a product: strict
        ("ينفع استخدم نتفليكس؟", "أيوه ينفع، نتفليكس بيشتغل على الموبايل."),
        # a company word: strict
        ("ايه هي شركة ابل؟", "ابل شركة تكنولوجيا كبيرة."),
        # another availability word beside «ينفع»: strict
        ("ينفع اتعلم برمجة لوحدي؟", "أيوه ينفع، الكورس متاح ومجاني."),
        # Latin letters (a likely brand or product): strict
        ("ينفع اتعلم برمجة لوحدي؟", "أيوه ينفع، ابدأ بـ Python وبعدين كمل."),
    ],
)
async def test_the_strict_cases_are_exactly_as_they_were(
    db_session, identities, monkeypatch, question, answer
):
    reply = await _ask(db_session, identities, monkeypatch, question, answer)
    assert NOTE not in reply, reply


def test_an_answer_with_a_sourced_claim_is_not_a_general_answer():
    """Mixed answers keep the strict rule: one sourced claim and it is not plain."""
    from types import SimpleNamespace

    question = "ايه الفرق بين السرعة والتسارع؟"
    reply = "السرعة هي معدل تغير المكان. والتسارع هو معدل تغير السرعة."
    claims, kept, dropped = claim_ledger.evaluate(reply, [], question, [])
    assert dropped and claim_ledger._plain_general_answer(question, reply, claims)

    sourced = claim_ledger.LedgerEntry(
        claim=claims[0].claim,
        spans=(SimpleNamespace(sentence="x", url="https://a.example", kind="web"),),
    )
    assert not claim_ledger._plain_general_answer(
        question, reply, [sourced, claims[1]]
    )
