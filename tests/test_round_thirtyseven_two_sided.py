"""Round thirty-seven: a two-product question is two questions.

Live defect this closes, no anchor needed: «بكام أنغامي وشاهد؟» with snippets
for one product only answered for that product and never said the other side
had no source, which with a citation reads as the answer to both.

Evidence note: the search is stubbed and the client is scripted, so these pin
what the gate and the reply builder do with the spans that come back, not what
a live model would write.
"""

from app import web_search
from app.brain.drafting import BrainService
from tests.test_brain_drafting import ScriptedClient, brain_settings
from tests.test_round_thirty_evidence import _reply, db_session, identities
from tests.test_integration_outbox_flow import seed_connector

SHAHID_MONTHLY = "اشتراك شاهد 49 جنيه في الشهر."
ANGHAMI_MONTHLY = "اشتراك أنغامي 99 جنيه في الشهر."
ANGHAMI_YEARLY = "اشتراك أنغامي 199 جنيه في السنة."


def _stub(monkeypatch, snippets, calls):
    async def fake_search(query, **_kwargs):
        calls.append(query)
        return web_search.SearchOutcome("ok", snippets, providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)


def _two(sentence, prefix):
    return [
        {"title": "", "url": f"https://{prefix}1.example/a", "snippet": sentence},
        {"title": "", "url": f"https://{prefix}2.example/b", "snippet": sentence + " حسب الموقع"},
    ]


async def _ask(db_session, identities, monkeypatch, snippets, scripted, tag):
    await seed_connector(db_session, identities)
    calls = []
    _stub(monkeypatch, snippets, calls)
    client = ScriptedClient(scripted)
    service = BrainService(db_session, settings=brain_settings(), client=client)
    return await _reply(service, identities, "بكام أنغامي وشاهد؟", tag)


async def test_a_two_product_question_names_the_product_it_could_not_source(
    db_session, identities, monkeypatch
):
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(ANGHAMI_MONTHLY, "a") + _two(ANGHAMI_MONTHLY, "b"),
        ANGHAMI_MONTHLY,
        "T1",
    )

    assert "99" in reply or "شاهد" in reply, reply
    if "49" not in reply:
        assert "شاهد" in reply, reply


async def test_a_month_and_a_year_are_never_paired(
    db_session, identities, monkeypatch
):
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(SHAHID_MONTHLY, "a") + _two(ANGHAMI_YEARLY, "b"),
        SHAHID_MONTHLY + " " + ANGHAMI_YEARLY,
        "T2",
    )

    assert not ("49" in reply and "199" in reply), reply
