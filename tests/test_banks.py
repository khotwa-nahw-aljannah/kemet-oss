"""The banks answer only when they actually hold the answer."""

from __future__ import annotations

import json

import pytest

from app import banks


@pytest.fixture()
def banks_dir(tmp_path):
    meta = {
        "leaf": "phy_x",
        "subject": "فيزياء",
        "bank_name": "الفيزياء — الحث الكهرومغناطيسي وقانون فاراداي",
        "source": "كتاب الفيزياء — الصف الثالث الثانوي",
        "source_pages": "٤٢-٤٤",
        "checked": "كل بند متطابق مع نص الصفحة",
        "provenance": {"نص الكتاب": 1},
    }
    item = {
        "q": "قانون فاراداي للحث الكهرومغناطيسي بيقول إيه؟",
        "options": ["القوة الدافعة المستحثة تتناسب مع معدل تغير الفيض", "الجهد يساوي المقاومة في التيار", "الشحنة محفوظة", "الكتلة لا تفنى"],
        "correct": 0,
        "explanation": "القوة الدافعة الكهربية المستحثة في ملف تتناسب طرديا مع معدل تغير الفيض المغناطيسي وعدد اللفات.",
    }
    (tmp_path / "phy_x.meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "phy_x.json").write_text(json.dumps([item], ensure_ascii=False), encoding="utf-8")
    banks.reload()
    return str(tmp_path)


def test_a_matching_question_finds_its_item(banks_dir):
    hits = banks.search("قانون فاراداي للحث الكهرومغناطيسي", directory=banks_dir)
    assert hits
    assert hits[0].leaf == "phy_x"


def test_the_citation_names_the_book_and_the_page(banks_dir):
    hit = banks.search("قانون فاراداي للحث الكهرومغناطيسي", directory=banks_dir)[0]
    assert "كتاب الفيزياء" in hit.citation
    assert "٤٢-٤٤" in hit.citation


def test_a_question_the_banks_do_not_hold_returns_nothing(banks_dir):
    assert banks.search("كم سعر الدولار النهاردة في مصر", directory=banks_dir) == []


def test_the_reply_carries_the_answer_and_the_source(banks_dir):
    hit = banks.search("قانون فاراداي للحث الكهرومغناطيسي", directory=banks_dir)[0]
    reply = banks.compose(hit)
    assert "معدل تغير الفيض" in reply
    assert "صفحة" in reply


def test_a_computed_bank_says_so(banks_dir, tmp_path):
    meta = json.loads((tmp_path / "phy_x.meta.json").read_text(encoding="utf-8"))
    meta["checked"] = "الإجابات محسوبة بقوانين الكتاب"
    (tmp_path / "phy_x.meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    banks.reload()
    hit = banks.search("قانون فاراداي للحث الكهرومغناطيسي", directory=banks_dir)[0]
    assert "محسوبة على قواعد الكتاب" in banks.compose(hit)


def test_a_missing_directory_is_not_an_error():
    assert banks.search("قانون فاراداي", directory="/nonexistent/banks") == []


def _fake_ask(reply):
    async def ask(_prompt):
        return reply
    return ask


def test_a_yes_from_the_verify_is_answered(banks_dir):
    import asyncio

    reply = asyncio.run(banks.answer(
        "قانون فاراداي للحث الكهرومغناطيسي",
        _fake_ask("نعم"),
        directory=banks_dir,
    ))
    assert reply and "معدل تغير الفيض" in reply


def test_a_no_from_the_verify_is_an_honest_nothing(banks_dir):
    import asyncio

    assert asyncio.run(banks.answer(
        "قانون فاراداي للحث الكهرومغناطيسي",
        _fake_ask("لا"),
        directory=banks_dir,
    )) is None


def test_a_number_instead_of_a_verdict_is_refused(banks_dir):
    import asyncio

    assert asyncio.run(banks.answer(
        "قانون فاراداي للحث الكهرومغناطيسي",
        _fake_ask("١"),
        directory=banks_dir,
    )) is None


def test_a_verdict_with_words_around_it_is_refused():
    assert banks._said_yes("نعم، البند ده بيجاوب السؤال") is False
    assert banks._said_yes("") is False
    assert banks._said_yes("لا") is False


def test_a_bare_yes_with_punctuation_is_read():
    assert banks._said_yes("نعم.") is True
    assert banks._said_yes(" «نعم» ") is True


class _FakeClient:
    def __init__(self, reply):
        self.reply = reply

    async def complete(self, _messages, *, temperature=None):
        self.temperature = temperature
        return self.reply


def _service(reply):
    from app.brain.drafting import BrainService

    service = object.__new__(BrainService)
    service._client = _FakeClient(reply)
    return service


def test_the_brain_answers_from_a_bank_when_the_verdict_is_yes(banks_dir, monkeypatch):
    import asyncio

    monkeypatch.setenv("KEMET_BANKS_DIR", banks_dir)
    banks.reload()
    reply = asyncio.run(
        _service("نعم").answer_from_banks(question="قانون فاراداي للحث الكهرومغناطيسي")
    )
    assert reply and "معدل تغير الفيض" in reply
    assert "صفحة" in reply


def test_the_brain_asks_the_verify_at_temperature_zero(banks_dir, monkeypatch):
    import asyncio

    monkeypatch.setenv("KEMET_BANKS_DIR", banks_dir)
    banks.reload()
    service = _service("نعم")
    asyncio.run(
        service.answer_from_banks(question="قانون فاراداي للحث الكهرومغناطيسي")
    )
    assert service._client.temperature == 0.0


def test_the_brain_sends_nothing_when_the_verdict_is_no(banks_dir, monkeypatch):
    import asyncio

    monkeypatch.setenv("KEMET_BANKS_DIR", banks_dir)
    banks.reload()
    assert asyncio.run(
        _service("لا").answer_from_banks(question="قانون فاراداي للحث الكهرومغناطيسي")
    ) is None


def _bank(tmp_path, name, items, meta_extra=None):
    meta = {
        "leaf": name,
        "subject": "فيزياء",
        "bank_name": "الفيزياء — الحث الكهرومغناطيسي",
        "source": "كتاب الفيزياء — الصف الثالث الثانوي",
        "source_pages": "٤٢-٤٤",
        "checked": "كل بند متطابق مع نص الصفحة",
        "provenance": {"نص الكتاب": len(items)},
    }
    meta.update(meta_extra or {})
    (tmp_path / f"{name}.meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (tmp_path / f"{name}.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")


def test_a_worked_example_is_not_the_answer_to_a_plain_question(tmp_path):
    worked = {
        "q": "تعبير ثابت الاتزان Kc للتفاعل N2O4 ⇌ 2NO2 هو ...",
        "options": ["Kc = [NO2]² ÷ [N2O4]", "Kc = [N2O4] ÷ [NO2]²", "Kc = [NO2] ÷ [N2O4]", "Kc = 1"],
        "correct": 0,
        "explanation": "قيمة Kc نقصت من ٦٧ عند ٨٥٠ إلى ٥٠ عند ٤٤٨، أي أنها تقل بارتفاع درجة الحرارة.",
    }
    _bank(tmp_path, "chem_x", [worked])
    banks.reload()
    # A question about the equilibrium shift is not a request for that arithmetic.
    assert banks.search("لو رفعت درجة الحرارة في تفاعل طارد للحرارة إيه اللي يحصل للاتزان", directory=str(tmp_path)) == []


def test_a_numeric_question_may_use_a_worked_example(tmp_path):
    worked = {
        "q": "احسب قيمة Kc عند ٤٤٨ درجة",
        "options": ["٥٠", "٦٧", "١٠٠", "٢٥"],
        "correct": 0,
        "explanation": "قيمة Kc نقصت من ٦٧ عند ٨٥٠ إلى ٥٠ عند ٤٤٨.",
    }
    _bank(tmp_path, "chem_y", [worked])
    banks.reload()
    hits = banks.search("احسب قيمة Kc عند ٤٤٨ درجة", directory=str(tmp_path))
    assert hits and hits[0].leaf == "chem_y"


def test_arabic_punctuation_does_not_glue_onto_the_word():
    assert banks.tokens("إيه معنى الحاملات؟") == banks.tokens("إيه معنى الحاملات")
    assert "الحاملات" in banks.tokens("إيه معنى الحاملات؟")


def test_a_reply_does_not_say_the_answer_twice(banks_dir):
    hit = banks.search("قانون فاراداي للحث الكهرومغناطيسي", directory=banks_dir)[0]
    reply = banks.compose(hit)
    # the right option's wording is already inside the explanation
    assert reply.count("معدل تغير الفيض") == 1


def test_a_reply_does_not_name_the_source_twice(banks_dir):
    hit = banks.search("قانون فاراداي للحث الكهرومغناطيسي", directory=banks_dir)[0]
    reply = banks.compose(hit)
    assert reply.count("كتاب الفيزياء") <= 1


def _kafara_items():
    return [
        {
            "q": "المكفر في كفارة اليمين",
            "options": ["الحر الرشيد", "الصغير", "الكافر", "المجنون"],
            "correct": 0,
            "explanation": "وكفارة اليمين هو المكفر، الحر الرشيد ولو كافرًا.",
        },
        {
            "q": "صفة كفارة اليمين",
            "options": ["مخيرة بين ثلاث", "على الترتيب", "الصيام أولًا", "الإطعام أولًا"],
            "correct": 0,
            "explanation": "واختصت من بين الكفارات بكونها مخيرة في الابتداء بين الإطعام والكسوة والعتق.",
        },
        {
            "q": "دليل التخيير في كفارة اليمين",
            "options": ["خبر مسلم", "خبر البخاري", "القياس", "الإجماع"],
            "correct": 0,
            "explanation": "لخبر مسلم: كفارة النذر كفارة يمين.",
        },
        {
            "q": "تكرار كفارة اليمين",
            "options": ["لا يتكرر", "يتكرر", "يتكرر مرتين", "يتكرر ثلاثًا"],
            "correct": 0,
            "explanation": "الكفارة لا تتكرر بتكرار اليمين على الفعل الواحد.",
        },
    ]


def _counting_ask(replies):
    seen = []

    async def ask(prompt):
        seen.append(prompt)
        return replies[min(len(seen) - 1, len(replies) - 1)]

    return ask, seen


def test_a_short_question_may_rest_on_one_rare_word(tmp_path):
    # «حد السرقة؟» has one content word; refusing it for having only one was
    # the reason every short question came back empty.
    _bank(tmp_path, "fiqh_one", [{
        "q": "السرقة لغة",
        "options": ["أخذ المال خفية", "أخذ المال علانية", "القتل", "الزنا"],
        "correct": 0,
        "explanation": "وهي لغة أخذ المال خفية.",
    }], meta_extra={"bank_name": "الفقه — السرقة"})
    banks.reload()
    hits = banks.search("السرقة", directory=str(tmp_path))
    assert hits and hits[0].leaf == "fiqh_one"


def test_one_common_word_is_still_not_enough(tmp_path):
    # A word in a large share of the banks says nothing about which item
    # answers the question, so it may not stand alone.
    items = [{
        "q": f"بند رقم {n}",
        "options": ["أ", "ب", "ج", "د"],
        "correct": 0,
        "explanation": "شرح البند في كتاب الفقه.",
    } for n in range(60)]
    _bank(tmp_path, "fiqh_many", items, meta_extra={"bank_name": "الفقه"})
    banks.reload()
    assert banks.search("الفقه", directory=str(tmp_path)) == []


def test_the_stemmed_pass_finds_a_word_the_exact_pass_misses(tmp_path):
    _bank(tmp_path, "fiqh_stem", [{
        "q": "صفة كفارة اليمين",
        "options": ["مخيرة", "مرتبة", "صيام", "إطعام"],
        "correct": 0,
        "explanation": "واختصت بكونها مخيرة في الابتداء.",
    }], meta_extra={"bank_name": "الفقه"})
    banks.reload()
    # «بالكفارات» is not written anywhere in the item, so the exact index has
    # no posting for it; only the stemmed second pass can find it.
    assert banks.normalise("بالكفارات") not in banks.index(str(tmp_path)).postings
    hits = banks.search("بالكفارات", directory=str(tmp_path), limit=3)
    assert hits and hits[0].leaf == "fiqh_stem"


def test_a_stripped_particle_does_not_merge_two_different_words():
    # «ك» and «و» are the conjunction and a preposition, but stripping them
    # from a word that merely starts with them merges unrelated words.
    assert banks._stemmed_tokens("كتاب") != banks._stemmed_tokens("تابع")
    same = banks._stemmed_tokens("كفارة")
    assert banks._stemmed_tokens("وكفارة") == same
    assert banks._stemmed_tokens("الكفارة") == same
    assert banks._stemmed_tokens("بالكفارات") == same


def _kafara_dir(tmp_path):
    """Four items on one topic, plus filler, so the topic words stay rare."""
    _bank(tmp_path, "fiqh_chain", _kafara_items())
    filler = [{
        "q": f"بند في باب آخر رقم {n}",
        "options": ["أ", "ب", "ج", "د"],
        "correct": 0,
        "explanation": "شرح بند في باب آخر من الكتاب.",
    } for n in range(60)]
    _bank(tmp_path, "fiqh_other", filler, meta_extra={"bank_name": "الفقه — باب آخر"})
    banks.reload()


def test_the_verify_reads_the_next_candidate_when_the_first_is_refused(tmp_path):
    import asyncio

    _kafara_dir(tmp_path)
    hits = banks.search("صفة كفارة اليمين", directory=str(tmp_path), limit=3)
    assert len(hits) >= 2
    ask, seen = _counting_ask(["لا", "نعم"])
    reply = asyncio.run(banks.answer("صفة كفارة اليمين", ask, directory=str(tmp_path)))
    assert len(seen) == 2
    assert reply and hits[1].explanation.strip()[:20] in reply


def test_the_verify_stops_at_the_first_yes(tmp_path):
    import asyncio

    _kafara_dir(tmp_path)
    ask, seen = _counting_ask(["نعم"])
    reply = asyncio.run(banks.answer("صفة كفارة اليمين", ask, directory=str(tmp_path)))
    assert len(seen) == 1
    assert reply


def test_the_verify_asks_at_most_three_candidates(tmp_path):
    import asyncio

    _kafara_dir(tmp_path)
    assert len(banks.search("صفة كفارة اليمين", directory=str(tmp_path), limit=8)) >= 4
    ask, seen = _counting_ask(["لا"])
    assert asyncio.run(banks.answer("صفة كفارة اليمين", ask, directory=str(tmp_path))) is None
    assert len(seen) == 3


def _ruling_dir(tmp_path):
    """A definition item that outranks the item that states the ruling."""
    _bank(tmp_path, "fiqh_ruling", [
        {
            "q": "السرقة لغة",
            "options": ["أخذ المال خفية", "أخذ المال علانية", "القتل", "الزنا"],
            "correct": 0,
            "explanation": "وهي لغة أخذ المال خفية.",
        },
        {
            "q": "ما دون ربع الدينار في السرقة",
            "options": ["لا قطع فيه", "فيه قطع", "فيه تعزير", "فيه دية"],
            "correct": 0,
            "explanation": "لخبر مسلم: لا تقطع يد سارق إلا في ربع دينار فصاعدًا، فما دونه لا قطع فيه.",
        },
    ], meta_extra={"bank_name": "الفقه — السرقة"})
    filler = [{
        "q": f"بند في باب آخر رقم {n}",
        "options": ["أ", "ب", "ج", "د"],
        "correct": 0,
        "explanation": "شرح بند في باب آخر من الكتاب.",
    } for n in range(120)]
    _bank(tmp_path, "fiqh_elsewhere", filler, meta_extra={"bank_name": "الفقه — باب آخر"})
    banks.reload()


def test_a_definition_does_not_outrank_the_ruling_when_the_question_asks_for_one(tmp_path):
    _ruling_dir(tmp_path)
    hits = banks.search("إيه حد السرقة؟", directory=str(tmp_path), limit=3)
    assert hits
    assert hits[0].question != "السرقة لغة"
    assert any(hit.question == "ما دون ربع الدينار في السرقة" for hit in hits[:2])


def test_a_question_that_does_not_ask_for_a_ruling_keeps_its_order(tmp_path):
    _ruling_dir(tmp_path)
    assert banks._asks_for_ruling("إيه حد السرقة؟") is True
    assert banks._asks_for_ruling("إيه السرقة؟") is False
    # Nothing is demoted when the question asks for no ruling.
    hits = banks.search("إيه السرقة؟", directory=str(tmp_path), limit=3)
    assert hits
    assert any(hit.question == "السرقة لغة" for hit in hits)


def test_the_ruling_rule_reads_whole_words(tmp_path):
    # «حد» is two letters and `tokens` drops it, so the rule reads the
    # normalised text instead; and «الحد» is the same word with the article.
    assert banks._asks_for_ruling("إيه حد السرقة؟") is True
    assert banks._asks_for_ruling("إيه الحكم في كذا؟") is True
    assert banks._asks_for_ruling("إيه معنى الحاملات؟") is False


def test_the_ruling_rule_reads_plural_and_other_ruling_words():
    for q in ("ما شروط الذبائح؟", "ما أحكام السرقة؟", "هل يجوز الجمع؟", "إيه نصاب الزكاة؟",
              "ما أركان الخلع؟", "إيه مقدار الدية؟", "ما كفارات الإحرام؟"):
        assert banks._asks_for_ruling(q) is True, q
    for q in ("إيه معنى الحاملات؟", "إيه الذبائح؟", "إيه السرقة؟"):
        assert banks._asks_for_ruling(q) is False, q


def test_a_plural_ruling_question_is_not_answered_by_a_definition(tmp_path):
    _ruling_dir(tmp_path)
    hits = banks.search("ما شروط السرقة؟", directory=str(tmp_path), limit=3)
    assert hits
    assert hits[0].question != "السرقة لغة"


def test_a_naming_or_meant_item_counts_as_a_definition():
    class H:
        question = "سبب تسمية الذبائح"
    class M:
        question = "المراد بالسرقة في الآية"
    class R:
        question = "ما دون ربع الدينار"
    assert banks._is_definition(H) and banks._is_definition(M)
    assert not banks._is_definition(R)
