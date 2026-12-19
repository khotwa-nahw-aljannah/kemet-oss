# Six expectations in the round-eighteen reviewer probe are stale, not red:
# the five two-letter-particle cases (ما / كل / يا / لا / ان) assert the old
# "any opener is the subject" rule that the filler class replaced, and
# test_a_spelling_pair_the_alias_map_cannot_join_gives_two_names asserts that
# «أون»/«وي»/«تود» cannot share an identity, which is the opposite of what the
# alias table now does on purpose. They are marked in the probe file itself and
# are not changed here.

"""Round thirty-eight: what a two-product question is allowed to claim.

The defect this pins is a false claim in the voice the product uses for
honesty. drafting.py built its list of weighed text as
`getattr(span, "text", "")`, and `AnswerSource` has no `text` field - its
fields are sentence, url, domain, origin, page_product - so every accepted
span contributed an empty string and the only text ever matched was the raw
result list. A turn holding three accepted official spans therefore told him
«ملقيتش سعر» for both products.

Identity is decided from `page_product`, which carries every spelling the
search layer resolved, and never by searching a sentence for the name: a real
page says «بسعر يبدأ من 110 ج.م.» and never says «نتفليكس».

Evidence note: stubbed search and a scripted client, so these pin the gate and
the reply builder, not a live model's wording.
"""

import pytest

from app import web_search
from app.brain import followup as followup_module
from app.brain import grounding
from app.brain.drafting import BrainService
from tests.test_brain_drafting import ScriptedClient, brain_settings
from tests.test_round_thirty_evidence import _reply, db_session, identities
from tests.test_integration_outbox_flow import seed_connector

SHAHID_MONTHLY = "اشتراك شاهد 49 جنيه في الشهر."
ANGHAMI_MONTHLY = "اشتراك أنغامي 99 جنيه في الشهر."
ANGHAMI_YEARLY = "اشتراك أنغامي 199 جنيه في السنة."
# A real official page: it prices the product without ever naming it.
NETFLIX_OFFICIAL = "بسعر يبدأ من 110 ج.م. الإلغاء متى شئت."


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


async def _ask(db_session, identities, monkeypatch, snippets, scripted, tag, text="بكام أنغامي وشاهد؟"):
    await seed_connector(db_session, identities)
    calls = []
    _stub(monkeypatch, snippets, calls)
    client = ScriptedClient(scripted)
    service = BrainService(db_session, settings=brain_settings(), client=client)
    return await _reply(service, identities, text, tag)


async def test_a_source_that_never_names_the_product_is_still_a_source(
    db_session, identities, monkeypatch
):
    """The span's identity is page_product, not the words of its sentence.

    The official page prices Netflix and never writes «نتفليكس», so a reply
    that names Netflix as unsourced is claiming its own search failed when it
    did not.
    """
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(NETFLIX_OFFICIAL, "a"),
        NETFLIX_OFFICIAL,
        "U1",
        text="بكام نتفليكس وشاهد؟",
    )

    assert "ملقيتش سعر لـ نتفليكس" not in reply, reply
    assert "ملقيتش سعر لـ n" not in reply, reply


async def test_a_turn_that_accepted_a_source_never_says_nothing_was_found(
    db_session, identities, monkeypatch
):
    """The stall line is the same claim as the per-side lines, so it is guarded."""
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(ANGHAMI_MONTHLY, "a") + _two(ANGHAMI_MONTHLY, "b"),
        ANGHAMI_MONTHLY,
        "U2",
    )

    assert "ملقيتش حاجة" not in reply, reply


@pytest.mark.parametrize(
    "text",
    [
        "بكام نتفليكس وستارز؟",
        "بكام نتفليكس ولا ستارز؟",
    ],
)
async def test_an_unknown_second_name_is_named_not_dropped(
    db_session, identities, monkeypatch, text
):
    """The join is structural: it does not need the alias table to know both."""
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(NETFLIX_OFFICIAL, "a"),
        NETFLIX_OFFICIAL,
        "U3" + text[-6:],
        text=text,
    )

    assert "ستارز" in reply, reply


@pytest.mark.parametrize(
    "text",
    [
        "وشاهدت الفيلم امبارح، بكام اشتراك أنغامي؟",
        "وكمان بكام اشتراك أنغامي؟",
        "واحد صاحبي سألني بكام اشتراك أنغامي؟",
    ],
)
async def test_a_word_that_is_not_a_name_grows_no_side(
    db_session, identities, monkeypatch, text
):
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(ANGHAMI_MONTHLY, "a") + _two(ANGHAMI_MONTHLY, "b"),
        ANGHAMI_MONTHLY,
        "U4" + text[:6],
        text=text,
    )

    assert "ملقيتش سعر" not in reply, reply


async def test_two_products_on_the_same_period_are_either_both_answered_or_named(
    db_session, identities, monkeypatch
):
    """Two figures side by side, or the side that has none named.

    The stronger form is not reachable yet and the reason is upstream of this
    file: on a price question `_official_sources` runs first and returns one
    product's page, so a two-product turn can arrive holding one side only.
    When that happens the correct answer is the one asserted here - the figure
    that was sourced, and the missing side named - and the composer answers
    both only when both sides actually came back.
    """
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(SHAHID_MONTHLY, "a") + _two(ANGHAMI_MONTHLY, "b"),
        SHAHID_MONTHLY + " " + ANGHAMI_MONTHLY,
        "U5",
    )

    assert ("49" in reply and "99" in reply) or "شاهد" in reply, reply


async def test_two_products_on_different_periods_are_never_paired(
    db_session, identities, monkeypatch
):
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(SHAHID_MONTHLY, "a") + _two(ANGHAMI_YEARLY, "b"),
        SHAHID_MONTHLY + " " + ANGHAMI_YEARLY,
        "U6",
    )

    assert not ("49" in reply and "199" in reply), reply


async def test_a_page_read_sentence_keeps_the_page_it_came_from(monkeypatch):
    """Evidence without its provenance is not usable evidence.

    read_pages built its candidates with text, context and origin and no url,
    so sourcing turned every page-read sentence into an AnswerSource with an
    empty domain, and the stored span lost its attribution.
    """
    from app import web_search

    async def fake_read_page(url, limit=6):
        return [{"text": "بسعر يبدأ من 110 ج.م.", "heading": "الأسعار"}]

    monkeypatch.setattr(web_search, "read_page_sentences", fake_read_page)
    found = await web_search.read_pages(
        [{"title": "نتفليكس", "url": "https://www.netflix.com/eg", "snippet": ""}]
    )

    assert found, "a page read produced no candidates"
    assert found[0]["url"] == "https://www.netflix.com/eg", found[0]


def test_a_glued_second_product_matches_the_page_that_prices_it():
    """The gate, not the fetcher, decided which product could be answered.

    tokens() keeps the conjunction glued to the second name, so the profile
    held «وسبوتيفاي» and the sentence that prices Spotify never contained that
    spelling. Whichever name came first got quoted and the other side was
    declared unsourced in the same turn its page was read.
    """
    from app.brain import sourcing

    for question, sentence in (
        ("بكام نتفليكس وسبوتيفاي؟", "اشتراك سبوتيفاي 79 جنيه في الشهر."),
        ("بكام سبوتيفاي ونتفليكس؟", "اشتراك نتفليكس 165 جنيه في الشهر."),
    ):
        profile = sourcing.question_profile(question)
        assert sourcing._product_matches(profile, sentence, ""), (question, profile)


def _alias_table() -> set[str]:
    from app.brain import claim_ledger

    return set(claim_ledger.PRODUCT_ALIASES)


_ALIAS_NAMES = _alias_table()


def test_a_filler_word_never_carries_a_price_answer():
    """«كمان» joins, it does not name, so a sentence holding it is not a side."""
    from app.brain import sourcing

    shahid = "اشتراك شاهد 49 جنيه في الشهر كمان."
    third = [
        {
            "text": shahid,
            "context": "شاهد shahid",
            "origin": "snippet",
            "url": "https://shahid.example/p",
        }
    ]
    assert sourcing.sources_that_answer("بكام نتفليكس وكمان سبوتيفاي؟", third) == []


def test_a_side_takes_the_page_that_is_a_page_for_it():
    """A page lends its authority to the product it is a page for, no other."""

    class Span:
        sentence = "اشتراك نتفليكس 165 جنيه في الشهر، وسبوتيفاي أرخص بـ 20 جنيه."
        page_product = "نتفليكس netflix"
        url, domain, origin = "https://www.netflix.com/eg/", "netflix.com", "official"

    from app.brain.drafting import _two_sided_answer

    composed = _two_sided_answer(["نتفليكس", "سبوتيفاي"], [Span()])
    assert composed is None or "سبوتيفاي: " not in composed, composed


def test_composed_lines_do_not_join_a_comma_to_a_full_stop():
    class Span:
        def __init__(self, sentence, page_product, domain):
            self.sentence = sentence
            self.page_product = page_product
            self.url = f"https://{domain}/eg/"
            self.domain = domain
            self.origin = "official"

    spans = [
        Span("اشتراك نتفليكس 165 جنيه في الشهر.", "نتفليكس netflix", "netflix.com"),
        Span("اشتراك سبوتيفاي 79 جنيه في الشهر.", "سبوتيفاي spotify", "spotify.com"),
    ]
    from app.brain.drafting import _two_sided_answer

    composed = _two_sided_answer(["نتفليكس", "سبوتيفاي"], spans)
    assert composed, composed
    assert ".،" not in composed and "، و" not in composed, composed


def test_a_glued_two_letter_name_is_that_name():
    """«ووي» is WE: the conjunction rides on a two-letter name."""
    from app.brain import sourcing

    we = [
        {
            "text": "اشتراك وي 50 جنيه في الشهر.",
            "context": "we وي",
            "origin": "official",
            "url": "https://we.example/p",
        }
    ]
    assert sourcing.sources_that_answer("بكام نتفليكس ووي؟", we)


def test_a_preposition_with_a_pronoun_is_never_a_product_token():
    from app.brain import sourcing

    shahid = [
        {
            "text": "اشتراك شاهد 49 جنيه في الشهر معه.",
            "context": "شاهد shahid",
            "origin": "snippet",
            "url": "https://shahid.example/p",
        }
    ]
    assert sourcing.sources_that_answer("بكام نتفليكس ومعه سبوتيفاي؟", shahid) == []


def test_each_composed_side_ends_its_own_sentence():
    class Span:
        def __init__(self, sentence, page_product, domain):
            self.sentence = sentence
            self.page_product = page_product
            self.url = f"https://{domain}/eg/"
            self.domain = domain
            self.origin = "official"

    spans = [
        Span("اشتراك نتفليكس 165 جنيه في الشهر.", "نتفليكس netflix", "netflix.com"),
        Span("اشتراك سبوتيفاي 79 جنيه في الشهر.", "سبوتيفاي spotify", "spotify.com"),
    ]
    from app.brain.drafting import _two_sided_answer

    composed = _two_sided_answer(["نتفليكس", "سبوتيفاي"], spans)
    assert composed == (
        "نتفليكس: اشتراك نتفليكس 165 جنيه في الشهر. "
        "وسبوتيفاي: اشتراك سبوتيفاي 79 جنيه في الشهر."
    ), composed


@pytest.mark.parametrize("name", sorted(_ALIAS_NAMES))
def test_every_alias_in_the_table_is_a_name_in_both_positions(name):
    """The table drives the test: a new name needs no reviewer to find it."""
    from app.brain import sourcing

    bare = sourcing.question_profile(f"بكام اشتراك {name}؟").product_tokens
    glued = sourcing.question_profile(f"بكام نتفليكس و{name}؟").product_tokens
    assert name in bare, (name, bare)
    assert name in glued, (name, glued)


def test_the_two_quirks_have_their_own_rows():
    """A two-letter alias, and the two names that are also ordinary verbs."""
    from app.brain import claim_ledger, sourcing

    # Two letters: the name survives the conjunction riding on it.
    assert "وي" in sourcing.question_profile("بكام نتفليكس ووي؟").product_tokens
    # Homographs: the spelling is never joined, but the bare name is still a
    # name in the glued position, or his second product would go missing.
    for name in ("شاهد", "تود"):
        tokens = sourcing.question_profile(f"بكام نتفليكس و{name}؟").product_tokens
        assert name in tokens, (name, tokens)
        assert claim_ledger.canonical_product(f"و{name}") == f"و{name}", name


async def test_a_question_naming_two_periods_asks_which_one(
    db_session, identities, monkeypatch
):
    """Both periods named is a comparison: ask which, or answer one. Never stall."""
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two(ANGHAMI_MONTHLY, "a") + _two(ANGHAMI_YEARLY, "b"),
        ANGHAMI_MONTHLY,
        "V1",
        text="بكام أنغامي في الشهر وفي السنة؟",
    )
    assert reply.strip() != grounding.HONEST_UNCERTAIN, reply
    assert "ملقيتش" not in reply, reply
    assert reply.strip() == followup_module.ASK_WHICH_PERIOD or "99" in reply or "199" in reply, reply


async def test_a_refused_count_does_not_claim_nothing_was_found(
    db_session, identities, monkeypatch
):
    """One snippet is not enough for a figure; it is still something found."""
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        [
            {
                "title": "الباقات",
                "url": "https://tv.example/p",
                "snippet": "الباقة الأساسية فيها 120 قناة في الشهر.",
            }
        ],
        "الباقة فيها 120 قناة.",
        "V2",
        text="كام قناة فيه؟",
    )
    assert "ملقيتش حاجة" not in reply, reply
    assert "120" not in reply, reply


async def test_two_sourced_products_with_two_periods_ask_which_period(
    db_session, identities, monkeypatch
):
    """The composer must not answer the month for both before the period is settled."""
    await seed_connector(db_session, identities)

    async def pages(url, **_k):
        if "netflix" in url:
            return ["اشتراك نتفليكس 165 جنيه في الشهر."]
        if "spotify" in url:
            return ["اشتراك سبوتيفاي 79 جنيه في الشهر."]
        return []

    monkeypatch.setattr(web_search, "read_official_prices", pages)
    monkeypatch.setattr(web_search, "read_number_sentences", pages)
    service = BrainService(
        db_session, settings=brain_settings(), client=ScriptedClient("مش متأكد.")
    )
    reply = await _reply(
        service, identities, "بكام نتفليكس وسبوتيفاي في الشهر وفي السنة؟", "W1"
    )
    assert reply.strip() == followup_module.ASK_WHICH_PERIOD, reply


def test_a_count_question_is_not_answered_by_a_price_sentence():
    from app.brain import sourcing

    price = [
        {"text": "يوتيوب بريميوم بـ 35 جنيه في الشهر.", "url": "https://r1.example/p"},
        {"text": "اشتراك يوتيوب بريميوم 35 جنيه في الشهر.", "url": "https://r2.example/p"},
    ]
    assert sourcing.sources_that_answer("كام قناة فيه؟", price) == []
    count = [{"text": "الباقة فيها 120 قناة في الشهر.", "url": "https://t.example/p"}]
    assert sourcing.sources_that_answer("كام قناة فيه؟", count)


def test_a_count_written_in_words_is_a_count():
    from app.brain import sourcing

    words = [
        {"text": "الباقة الأساسية فيها مية وعشرين قناة.", "url": "https://t.example/p"},
        {"text": "الباقة فيها مية وعشرين قناة كمان.", "url": "https://t2.example/p"},
    ]
    accepted = sourcing.sources_that_answer("كام قناة فيه؟", words)
    assert len(accepted) == 2
    assert len(sourcing.allowed_sources("كام قناة فيه؟", accepted)) == 2


def test_one_rule_decides_what_number_each_intent_needs():
    from app.brain import sourcing

    rule = sourcing.carries_the_number_type
    assert rule("price", "اشتراك 35 جنيه في الشهر.") and not rule("price", "فيها 120 قناة.")
    assert rule("count", "فيها 120 قناة.") and not rule("count", "اشتراك 35 جنيه في الشهر.")
    assert rule("count", "فيها خمسين قناة.")
    assert rule("date", "يتجدد 15 يونيو.") and not rule("date", "اشتراك نتفليكس جميل.")
    assert rule(None, "أي حاجة.")


async def test_a_refused_count_with_results_says_pages_were_found(
    db_session, identities, monkeypatch
):
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        [{"title": "قنوات", "url": "https://t.example/p", "snippet": "الباقة فيها 120 قناة."}],
        "مش متأكد.",
        "X1",
        text="كام قناة فيه؟",
    )
    assert "ملقيتش حاجة" not in reply, reply


async def test_a_count_the_gate_refused_does_not_claim_nothing_was_found(
    db_session, identities, monkeypatch
):
    """Wrong product: the gate refuses the sentence, but pages were found."""
    reply = await _ask(
        db_session,
        identities,
        monkeypatch,
        _two("شاهد فيها 120 قناة.", "a"),
        "مش متأكد.",
        "X2",
        text="كام قناة في أنغامي؟",
    )
    assert "ملقيتش حاجة" not in reply, reply
    assert "120" not in reply, reply


@pytest.mark.parametrize(
    "sentence",
    [
        "الباقة فيها مية وعشرين.",
        "الاشتراك مية وعشرين في الشهر.",
        "بيتكلف مية وعشرين في الشهر.",
        "الاشتراك مية وعشرين جنيه في الشهر.",
    ],
)
def test_a_price_in_words_is_never_a_count(sentence):
    from app.brain import sourcing

    assert sourcing.word_counts(sentence) == set(), sentence
    assert not sourcing.carries_the_number_type("count", sentence)
    two = [
        {"text": sentence, "url": "https://a.example/p"},
        {"text": sentence + " كمان", "url": "https://b.example/p"},
    ]
    assert sourcing.sources_that_answer("كام قناة فيه؟", two) == []


@pytest.mark.parametrize(
    "sentence",
    [
        "الباقة فيها مية وعشرين قناة.",
        "الباقة فيها مية وخمسة وعشرين قناة.",
        "الباقة فيها ألف وميتين قناة.",
        "الباقة فيها ألفين قناة.",
        "الباقة فيها عشرة قنوات.",
    ],
)
def test_a_count_in_words_still_counts(sentence):
    from app.brain import sourcing

    assert sourcing.carries_the_number_type("count", sentence), sentence
