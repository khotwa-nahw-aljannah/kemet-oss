"""التركيب ثم التحقق: جملة من المقطع، ومفيش رقم أو اسم من برّه."""
import asyncio

from app.brain.fact_compose import compose, contained

CHUNK = ("المشتري هو أكبر كوكب في المجموعة الشمسية، ويبلغ قطره 142,984 كيلومتر، "
         "ويليه زحل في الحجم.")
OTHER = "الشمس نجم في مركز المجموعة الشمسية، وقطرها 1,392,700 كيلومتر."


def _hits():
    return [{"body": OTHER, "page": 1, "doc_id": "book-text:x_1"},
            {"body": CHUNK, "page": 2, "doc_id": "book-text:x_2"}]


def test_containment_accepts_a_sentence_from_the_chunk():
    ok, _ = contained("المشتري هو أكبر كوكب في المجموعة الشمسية.", CHUNK)
    assert ok


def test_containment_rejects_a_number_that_is_not_in_the_chunk():
    ok, why = contained("المشتري أكبر كوكب وقطره 999,999 كيلومتر.", CHUNK)
    assert not ok, why


def test_compose_falls_through_to_the_chunk_that_answers():
    async def fake_call(prompt):
        if "1,392,700" in prompt:
            return "لا"
        return "المشتري هو أكبر كوكب في المجموعة الشمسية."

    sentence, hit = asyncio.run(compose("إيه أكبر كوكب في المجموعة الشمسية؟", _hits(), fake_call))
    assert sentence.startswith("المشتري"), sentence
    assert hit["page"] == 2


def test_compose_returns_nothing_when_no_chunk_answers():
    async def fake_call(prompt):
        return "لا"

    sentence, hit = asyncio.run(compose("إيه أكبر كوكب؟", _hits(), fake_call))
    assert sentence == "" and hit is None


def test_containment_accepts_a_nisba_variant_of_a_word_in_the_chunk():
    chunk = "العملة الرسمية في اليابان هي الين الياباني، ويصدره بنك اليابان."
    ok, why = contained("العملة الرسمية في اليابان هي الين الياباني.", chunk)
    assert ok, why


def test_containment_still_rejects_an_entity_absent_from_the_chunk():
    chunk = "العملة الرسمية في اليابان هي الين الياباني."
    ok, why = contained("العملة الرسمية في اليابان هي اليوان الصيني.", chunk)
    assert not ok, why


def test_a_sentence_no_source_sentence_says_is_refused():
    source = "المشتري هو أكبر كوكب في المجموعة الشمسية، ويبلغ قطره 142,984 كيلومتر."
    ok, why = contained("أرض زحل هو أكبر كوكب في المجموعة الشمسية.", source)
    assert not ok, why


def test_the_candidate_sentence_carries_the_asked_subject():
    from app.brain.fact_compose import candidate_sentences

    chunk = ("زحل هو أحد كواكب المجموعة الشمسية. المشتري هو أكبر كوكب في "
             "المجموعة الشمسية، ويبلغ قطره 142,984 كيلومتر.")
    out = candidate_sentences(chunk, "إيه أكبر كوكب في المجموعة الشمسية؟")
    assert out and "المشتري" in out[0], out


def test_the_relation_phrase_must_be_in_the_source_sentence():
    from app.brain.fact_compose import relation_present

    q = "إيه أكبر كوكب في المجموعة الشمسية؟"
    assert relation_present("المشتري هو أكبر كوكب في المجموعة الشمسية.", q)
    assert relation_present("المشتري هو أكبر الكواكب.", q)
    assert not relation_present("زحل أكبر من الأرض بكثير.", q)
    assert not relation_present("الشمس أكبر جرم في النظام الشمسي.", q)


def test_compose_refuses_a_chunk_that_only_compares_two_things():
    async def fake_call(prompt):
        return "زحل هو أكبر كوكب في المجموعة الشمسية."

    hits = [{"body": "زحل أكبر من الأرض بكثير في الحجم والكتلة، وهو سادس الكواكب.",
             "page": 7, "doc_id": "book-text:x_7"}]
    sentence, hit = asyncio.run(compose("إيه أكبر كوكب في المجموعة الشمسية؟", hits, fake_call))
    assert sentence == "" and hit is None


def test_the_definite_superlative_binds_by_head_or_by_scope():
    from app.brain.fact_compose import relation_present

    q = "إيه أكبر كوكب في المجموعة الشمسية؟"
    assert relation_present("المشتري هو الأكبر بين كواكب المجموعة الشمسية.", q)
    assert relation_present("المشتري هو الأكبر في المجموعة الشمسية.", q)
    assert not relation_present("زحل أكبر من الأرض بكثير.", q)
    assert not relation_present("الشمس أكبر جرم في النظام الشمسي.", q)
