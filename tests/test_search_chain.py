"""The search that says what happened, and the reply that follows from it.

An empty list used to be indistinguishable from a broken search, so a price
question came back as a deflection. These tests hold the chain: a status, a
second query, free providers with fallback, a page read for numbers, and the
honest line when nothing was found.
"""

import httpx
import pytest
from sqlalchemy import text

from app.brain import drafting as drafting_module
from app import web_search
from app.brain import grounding
from app.brain.drafting import BrainService

from tests.test_brain_drafting import (
    ScriptedClient,
    account_for,
    brain_settings,
    db_session,  # noqa: F401  (fixture)
    identities,  # noqa: F401  (fixture)
)
from tests.test_integration_outbox_flow import seed_connector

# The suite-wide fixture stubs search so tests never touch the network. These
# tests exercise the chain itself, so they hold the real functions.
REAL_OUTCOME = web_search.search_outcome
REAL_READ = web_search.read_number_sentences


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


DDG_PAGE = """
<a class="result__a" href="https://example.com/price">YouTube Premium price</a>
<a class="result__snippet">Premium costs 79 EGP a month in Egypt.</a>
"""


def test_the_question_becomes_a_query_without_its_question_words():
    variants = web_search.query_variants("بكام اشتراك يوتيوب بريميوم؟")

    assert variants[0] == "اشتراك يوتيوب بريميوم"
    assert 2 <= len(variants) <= web_search.MAX_VARIANTS
    assert all("بكام" not in variant for variant in variants)
    assert "سعر" in variants[1]


def test_a_price_question_wants_numbers_and_a_greeting_does_not():
    assert web_search.wants_numbers("بكام اشتراك يوتيوب؟")
    assert not web_search.wants_numbers("عامل إيه؟")


async def test_a_failing_provider_falls_through_to_the_next_one(monkeypatch):
    seen = []

    def handler(request):
        seen.append(str(request.url))
        if "lite.duckduckgo.com" in str(request.url):
            return httpx.Response(200, text=DDG_PAGE.replace('result__a', 'result-link'))
        if "duckduckgo.com" in str(request.url):
            return httpx.Response(500)
        return httpx.Response(200, text="")

    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    async with _client(handler) as client:
        outcome = await web_search.search_outcome(
            "بكام اشتراك يوتيوب بريميوم؟", client=client
        )

    assert outcome.status == "ok"
    assert outcome.results[0]["url"] == "https://example.com/price"
    assert "duckduckgo" in outcome.providers


async def test_every_provider_empty_is_reported_as_empty_not_failed(monkeypatch):
    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)

    def handler(request):
        return httpx.Response(200, text="<html><body>no results</body></html>")

    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    async with _client(handler) as client:
        outcome = await web_search.search_outcome("بكام الاشتراك؟", client=client)

    assert outcome.status == "empty"
    assert outcome.results == []


async def test_every_provider_broken_is_reported_as_failed(monkeypatch):
    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)

    def handler(request):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(web_search, "search_outcome", REAL_OUTCOME)
    async with _client(handler) as client:
        outcome = await web_search.search_outcome("بكام الاشتراك؟", client=client)

    assert outcome.status == "failed"


async def test_the_page_is_read_for_the_sentence_that_carries_the_price(monkeypatch):
    def handler(request):
        return httpx.Response(
            200,
            text=(
                "<html><body><p>الاشتراك 79 جنيه في الشهر.</p>"
                "<p>كلام من غير رقم.</p></body></html>"
            ),
        )

    monkeypatch.setattr(web_search, "read_number_sentences", REAL_READ)
    async with _client(handler) as client:
        sentences = await web_search.read_number_sentences(
            "https://example.com/price", client=client
        )

    assert any("79" in sentence for sentence in sentences)
    assert all(any(ch.isdigit() for ch in s) for s in sentences)


async def test_no_source_for_a_price_question_gets_the_honest_line(
    db_session, identities, monkeypatch
):
    """The defect: a deflection instead of the honest line."""
    await seed_connector(db_session, identities)

    async def nothing(question, **_kwargs):
        return web_search.SearchOutcome("empty", [], providers=["duckduckgo"])

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", nothing)

    client = ScriptedClient("لو عايز تفاصيل أكتر قوللي.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.SEARCH1",
        provider="whatsapp",
    )

    assert result["reply"] == grounding.HONEST_UNCERTAIN


def test_a_paid_source_is_named_not_used():
    line = web_search.paid_source_line(
        [
            {
                "url": "https://www.statista.com/outlook/premium",
                "title": "Premium forecast",
                "snippet": "subscription required",
            }
        ]
    )

    assert "statista.com" in line
    assert "مدفوع" in line


def test_the_loop_has_a_hard_ceiling():
    assert web_search.MAX_ATTEMPTS <= 30
    assert web_search.SEARCH_BUDGET_SECONDS <= 25
    assert len(web_search.query_variants("بكام اشتراك يوتيوب بريميوم؟")) <= web_search.MAX_VARIANTS


async def test_a_price_question_with_only_a_paid_source_says_so(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    async def paid(question, **_kwargs):
        return web_search.SearchOutcome(
            "ok",
            [
                {
                    "url": "https://www.statista.com/premium",
                    "title": "Premium",
                    "snippet": "subscription required",
                }
            ],
            providers=["duckduckgo"],
        )

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", paid)

    client = ScriptedClient("مش عارف السعر.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.PAID1",
        provider="whatsapp",
    )

    assert result["reply"].startswith(grounding.HONEST_UNCERTAIN)
    assert "statista.com" in result["reply"]


# ---------------------------------------------------------------------------
# Relevance, not presence: the exact text he got from the live build.
# ---------------------------------------------------------------------------

HIS_VERBATIM_BAD_REPLY = (
    "اشتراك يوتيوب بريميوم بيبدأ تقريبًا من 7.99 دولار في الشهر. "
    "لو عايز تفاصيل أكتر أو عروض محلية، اسأل دار الإفتاء أو شوف الموقع الرسمي."
)

US_RESULT = {
    "title": "YouTube Premium price",
    "url": "https://www.youtube.com/premium",
    "snippet": "Premium costs $13.99 a month in the US. It starts at 7.99 for students.",
}

EGYPT_RESULT_SECOND = {
    "title": "سعر يوتيوب بريميوم في مصر",
    "url": "https://example.com/youtube-premium-eg",
    "snippet": "اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه كل شهر.",
}

EGYPT_RESULT = {
    "title": "سعر يوتيوب بريميوم في مصر",
    "url": "https://www.youtube.com/premium-eg",
    "snippet": "سعر اشتراك يوتيوب بريميوم في مصر ١١٤.٩٩ جنيه شهريًا.",
}


SHAHID_RESULT = {
    "title": "سعر شاهد بريميوم في مصر",
    "url": "https://example.com/shahid-premium-eg",
    "snippet": "سعر اشتراك شاهد بريميوم في مصر ١١٤.٩٩ جنيه شهريًا.",
}

SHAHID_RESULT_SECOND = {
    "title": "اشتراك شاهد بريميوم في مصر بكام",
    "url": "https://example.org/shahid-premium-price",
    "snippet": "اشتراك شاهد بريميوم في مصر ١١٤.٩٩ جنيه كل شهر.",
}

async def test_the_us_price_never_answers_an_egypt_question(
    db_session, identities, monkeypatch
):
    """7.99 dollars came back for the Egypt price. It must not any more."""
    await seed_connector(db_session, identities)

    async def us_only(question, **_kwargs):
        return web_search.SearchOutcome("ok", [US_RESULT], providers=["duckduckgo"])

    async def no_pages(results, **_kwargs):
        return []

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", us_only)
    monkeypatch.setattr(drafting_module.web_search, "read_pages", no_pages)

    client = ScriptedClient(HIS_VERBATIM_BAD_REPLY)
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.USPRICE1",
        provider="whatsapp",
    )
    # ١٨ ديسمبر ٢٠٢٦: الصفحة اتجابت واترفضت، فالسطر مابقاش «ملقيتش مصدر»
    # (ده كلام غلط عن اللي حصل) — بقى يقول إن فيه صفحات ومفيش رقم يجاوب.
    assert not result["reply"].strip().startswith(grounding.HONEST_UNCERTAIN)
    assert "لقيت صفحات" in result["reply"]
    assert "7.99" not in result["reply"]
    assert "13.99" not in result["reply"]
    assert "الإفتاء" not in result["reply"]


async def test_an_accepted_egyptian_sentence_answers_when_the_model_deflects(
    db_session, identities, monkeypatch
):
    """No publisher to identify, two independent secondaries: the tier rule fires."""
    await seed_connector(db_session, identities)

    async def egypt(question, **_kwargs):
        return web_search.SearchOutcome(
            "ok", [SHAHID_RESULT, SHAHID_RESULT_SECOND], providers=["duckduckgo"]
        )

    async def no_pages(results, **_kwargs):
        return []

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", egypt)
    monkeypatch.setattr(drafting_module.web_search, "read_pages", no_pages)

    client = ScriptedClient("\u0644\u0648 \u0639\u0627\u064a\u0632 \u062a\u0641\u0627\u0635\u064a\u0644 \u0623\u0643\u062a\u0631 \u0642\u0648\u0644\u0644\u064a.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك شاهد بريميوم في مصر؟",
        provider_message_id="wamid.EGPRICE1",
        provider="whatsapp",
    )

    assert "١١٤.٩٩" in result["reply"]
    assert "example.com" in result["reply"]


async def test_a_reply_that_keeps_the_number_names_its_domain(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    async def egypt(question, **_kwargs):
        return web_search.SearchOutcome(
            "ok", [SHAHID_RESULT, SHAHID_RESULT_SECOND], providers=["duckduckgo"]
        )

    async def no_pages(results, **_kwargs):
        return []

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", egypt)
    monkeypatch.setattr(drafting_module.web_search, "read_pages", no_pages)

    client = ScriptedClient(SHAHID_RESULT["snippet"])
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك شاهد بريميوم في مصر؟",
        provider_message_id="wamid.EGPRICE2",
        provider="whatsapp",
    )

    assert "١١٤.٩٩" in result["reply"]
    assert "example.com" in result["reply"]


async def test_a_search_still_running_says_so_and_is_handed_to_the_worker(
    db_session, identities, monkeypatch
):
    await seed_connector(db_session, identities)

    async def running(question, **_kwargs):
        return web_search.SearchOutcome(
            "running", [], providers=["duckduckgo"], cursor=(3, 1)
        )

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", running)

    client = ScriptedClient()  # the model is never asked for a half answer
    service = BrainService(
        db_session, settings=brain_settings(embed_worker=True), client=client
    )

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.STILL1",
        provider="whatsapp",
    )

    assert result["reply"] == web_search.STILL_SEARCHING

    queued = (
        await db_session.execute(
            text("SELECT question, cursor, status FROM public.kemet_search_followups")
        )
    ).mappings().all()
    assert len(queued) == 1
    assert queued[0]["status"] == "pending"
    assert queued[0]["question"] == "بكام اشتراك يوتيوب بريميوم؟"


async def test_without_a_worker_it_does_not_promise_to_come_back(
    db_session, identities, monkeypatch
):
    """No worker, no promise: the honest line now instead of silence later."""
    await seed_connector(db_session, identities)

    async def running(question, **_kwargs):
        return web_search.SearchOutcome(
            "running", [], providers=["duckduckgo"], cursor=(3, 1)
        )

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", running)

    client = ScriptedClient()  # no half answer, and no model call either
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.NOWORKER1",
        provider="whatsapp",
    )

    assert result["reply"] == grounding.HONEST_UNCERTAIN
    queued = (
        await db_session.execute(
            text("SELECT count(*) FROM public.kemet_search_followups")
        )
    ).scalar_one()
    assert queued == 0


async def test_a_fresh_worker_heartbeat_counts_as_a_worker(
    db_session, identities, monkeypatch
):
    """A separate run_worker process keeps the promise, so it may be made."""
    await seed_connector(db_session, identities)
    await db_session.execute(
        text(
            "INSERT INTO public.kemet_worker_heartbeat (id, beat_at) "
            "VALUES (1, now()) ON CONFLICT (id) DO UPDATE SET beat_at = now()"
        )
    )
    await db_session.commit()

    async def running(question, **_kwargs):
        return web_search.SearchOutcome(
            "running", [], providers=["duckduckgo"], cursor=(3, 1)
        )

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", running)

    client = ScriptedClient()
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.HEARTBEAT1",
        provider="whatsapp",
    )

    assert result["reply"] == web_search.STILL_SEARCHING


async def test_the_followup_finishes_the_search_and_sends_a_second_message(
    db_session_factory, identities, monkeypatch
):
    """The rest of the search runs in the worker and answers in a new message."""
    from app import search_followup

    async with db_session_factory() as session:
        await seed_connector(session, identities)
        await search_followup.queue_followup(
            session,
            owner_id=identities["owner_id"],
            connector_account_id=identities["account_id"],
            recipient_id=identities["recipient_id"],
            provider="whatsapp",
            question="بكام اشتراك شاهد بريميوم في مصر؟",
            cursor=(1, 0),
        )
        await session.commit()

    async def egypt(question, **_kwargs):
        return web_search.SearchOutcome(
            "ok", [EGYPT_RESULT, EGYPT_RESULT_SECOND], providers=["duckduckgo"]
        )

    async def no_pages(results, **_kwargs):
        return []

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", egypt)
    monkeypatch.setattr(drafting_module.web_search, "read_pages", no_pages)
    monkeypatch.setattr(
        drafting_module.BrainService,
        "client",
        lambda self: ScriptedClient("لو عايز تفاصيل أكتر قوللي."),
    )

    counts = await search_followup.fire_due_followups(db_session_factory)

    assert counts["answered"] == 1

    async with db_session_factory() as session:
        drafts = (
            await session.execute(
                text("SELECT payload FROM public.kemet_connector_outbox")
            )
        ).mappings().all()
        followups = (
            await session.execute(
                text("SELECT status FROM public.kemet_search_followups")
            )
        ).mappings().all()

    sent = " ".join(str(draft["payload"]) for draft in drafts)
    assert "١١٤.٩٩" in sent
    assert followups[0]["status"] == "done"


async def test_a_reachable_publisher_means_two_resellers_cannot_answer(
    db_session, identities, monkeypatch
):
    """YouTube publishes its own price. Two pages agreeing on 35 are not it."""
    await seed_connector(db_session, identities)

    async def egypt(question, **_kwargs):
        return web_search.SearchOutcome(
            "ok", [EGYPT_RESULT, EGYPT_RESULT_SECOND], providers=["duckduckgo"]
        )

    async def no_pages(results, **_kwargs):
        return []

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", egypt)
    monkeypatch.setattr(drafting_module.web_search, "read_pages", no_pages)

    client = ScriptedClient("لو عايز تفاصيل أكتر قوللي.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="بكام اشتراك يوتيوب بريميوم؟",
        provider_message_id="wamid.PUBLISHER1",
        provider="whatsapp",
    )

    assert "١١٤.٩٩" not in result["reply"]
    assert "35" not in result["reply"]
    assert result["reply"] == grounding.HONEST_UNCERTAIN


async def test_a_source_that_was_found_and_refused_is_not_called_missing(
    db_session, identities, monkeypatch
):
    """سؤال الدولار رجّع المصري اليوم، والرد قال «ملقيتش مصدر واضح»."""
    await seed_connector(db_session, identities)

    found = web_search.SearchOutcome(
        "ok",
        [{"title": "سعر الدولار", "url": "https://www.almasryalyoum.com/news/details/1",
          "snippet": ""}],
        providers=["serper"],
    )

    async def hit(question, **_kwargs):
        return found

    async def nothing_accepted(self, question, results, **kwargs):
        return []

    monkeypatch.setattr(drafting_module.web_search, "search_outcome", hit)
    monkeypatch.setattr(BrainService, "_accepted_sources", nothing_accepted)

    client = ScriptedClient("مش عارف.")
    service = BrainService(db_session, settings=brain_settings(), client=client)

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="كام سعر الدولار مقابل الجنيه المصري النهاردة؟",
        provider_message_id="wamid.SEARCH2",
        provider="whatsapp",
    )

    assert result["reply"] == grounding.FOUND_BUT_NO_FIGURE
    assert "almasryalyoum" not in result["reply"]


def test_a_two_figure_sentence_is_quoted_not_resolved():
    """سعر عادي وسعر خاص: نقتبس ونسمّي المتجر، ومابنختارش رقم."""
    from app.brain.sourcing import AnswerSource

    line = drafting_module._quote_source_line([
        AnswerSource(
            sentence="السعر العادي 35,199 ج.م سعر خاص ...",
            url="https://2b.com.eg/ar/lenovo-ideapad-slim-3-15iru8",
            domain="2b.com.eg",
        )
    ])

    assert line is not None
    assert "35,199" in line
    assert "2b.com.eg" in line
    # اللينك من غير scheme عشان مايتشالش في تنظيف الرد
    assert "2b.com.eg/ar/lenovo-ideapad-slim-3-15iru8" in line
    assert drafting_module._quote_source_line([]) is None


def test_small_talk_is_a_greeting_not_a_search():
    """«اخبارك ايه النهاردة؟» كانت بتروح للبحث وتاخد ٢٧ ثانية."""
    assert drafting_module._looks_like_greeting("اخبارك ايه النهاردة؟")
    assert drafting_module._looks_like_greeting("عامل ايه النهاردة")
    assert not drafting_module._looks_like_greeting("السلام عليكم، الاشتراك بكام؟")
    assert not drafting_module._looks_like_greeting("اخبارك ايه في سعر الدولار")


def test_a_price_for_a_different_model_is_not_quoted():
    """٢٧٧٩ جنيه مش سعر لابتوب، والجملة كانت لموديل تاني."""
    from app.brain.sourcing import AnswerSource

    question = "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟"
    wrong = AnswerSource(
        sentence="يقدم Lenovo IdeaPad Slim 3 15IRH10 ... السعر العادي 2,779 ج.م سعر خاص",
        url="https://2b.com.eg/ar/lenovo-ideapad-slim-3-15irh10",
        domain="2b.com.eg",
    )
    assert drafting_module._quote_source_line([wrong], question) is None

    right = AnswerSource(
        sentence="السعر العادي 35,199 ج.م سعر خاص ... Lenovo IdeaPad Slim 3 15IRU8",
        url="https://2b.com.eg/ar/lenovo-ideapad-slim-3-15iru8",
        domain="2b.com.eg",
    )
    line = drafting_module._quote_source_line([right], question)
    assert line is not None and "35,199" in line

    other_product = AnswerSource(
        sentence="سعر جراب 2,779 ج.م",
        url="https://2b.com.eg/ar/cover",
        domain="2b.com.eg",
    )
    assert drafting_module._quote_source_line([other_product], question) is None


def test_an_instalment_line_is_not_quoted_as_a_price():
    """«valU ادفع ٢٩٠٠٠ جنيه/شهر» مش تمن اللابتوب."""
    from app.brain.sourcing import AnswerSource

    question = "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟"
    instalment = AnswerSource(
        sentence="valU ادفع 29,000 جنيه / شهر. Lenovo IdeaPad Slim 3 15IRH10",
        url="https://dream2000.com/p/1",
        domain="dream2000.com",
    )
    assert drafting_module._quote_source_line([instalment], question) is None
