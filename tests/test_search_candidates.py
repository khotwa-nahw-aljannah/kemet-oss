"""The candidates a search returned are written down.

`sourcing.rank()` decides which page answers, and nothing keeps the pages it
chose between: the candidates are gone by the next turn, so a change to the
ranking can only be tested against invented pages. This writes the candidate set
down, bounded per question, so a ranking change can later be scored against what
a search really returned.

Evidence note: scripted model, search stubbed.
"""

from sqlalchemy import text

from app import web_search
from app.brain.drafting import BrainService
from tests.test_brain_drafting import ScriptedClient, account_for, brain_settings
from tests.test_integration_outbox_flow import seed_connector
from tests.test_round_thirty_evidence import _reply, db_session, identities  # noqa: F401

QUESTION = "ايه هي منصة نون؟"
BOUND = 20


def _results(count: int) -> list[dict[str, str]]:
    return [
        {
            "title": f"صفحة {n}",
            "url": f"https://example{n}.example/noon",
            "snippet": f"نون منصة تسوق رقم {n}.",
        }
        for n in range(count)
    ]


async def _ask(session, identities, monkeypatch, results, tag="G66"):
    await seed_connector(session, identities)

    async def fake_search(query, **_kwargs):
        return web_search.SearchOutcome("ok", results, providers=["stubbed"])

    monkeypatch.setattr(web_search, "search_outcome", fake_search)
    service = BrainService(
        session,
        settings=brain_settings(),
        client=ScriptedClient("نون منصة تسوق.", "نون منصة تسوق."),
    )
    await _reply(service, identities, QUESTION, tag)


async def _rows(session, identities):
    result = await session.execute(
        text(
            "SELECT url, title, snippet, accepted FROM public.kemet_search_candidates"
            " WHERE owner_id = :owner ORDER BY url"
        ),
        {"owner": identities["owner_id"]},
    )
    return result.mappings().all()


async def test_the_candidates_a_search_returned_are_written_down(
    db_session, db_session_factory, identities, monkeypatch
):
    await _ask(db_session, identities, monkeypatch, _results(3))

    # A fresh session, so the rows have to be committed and not merely sitting
    # in the turn's open transaction.
    async with db_session_factory() as fresh:
        rows = await _rows(fresh, identities)
    assert [row["url"] for row in rows] == [
        f"https://example{n}.example/noon" for n in range(3)
    ], "the pages the search returned were not kept"
    assert rows[0]["snippet"] == "نون منصة تسوق رقم 0."
    assert rows[0]["title"] == "صفحة 0"


async def test_one_question_keeps_only_the_newest_candidates(
    db_session, identities, monkeypatch
):
    await _ask(db_session, identities, monkeypatch, _results(30))

    rows = await _rows(db_session, identities)
    assert len(rows) == BOUND, f"{len(rows)} candidates kept for one question"
    assert "https://example0.example/noon" not in [row["url"] for row in rows]
