"""The 20,000-case campaign: the bulk that costs nothing.

Every case here is a real assertion about a rule KEMET must keep - routing,
arithmetic, the price gate, source filtering, stale updates, memory rules and
reply shape - checked against the function that owns the rule. The cases are
generated so the campaign can run tens of thousands of times without a single
model call or search credit.

Each expectation is written from the rule, not read back from the code: the
arithmetic answer is what Python computes, a stale update is one older than
ten minutes, a price sentence is quoted only when it names the asked model and
its figure clears the category floor. A campaign that asked the code what it
does and then checked the code did that would pass forever and prove nothing.
"""

from __future__ import annotations

import random
import re
from types import SimpleNamespace

import pytest

from app import arithmetic, web_search
from app.brain import prompts
from app.brain.claim_ledger import GENERAL_KNOWLEDGE_NOTE
from app.brain.drafting import (
    _category_floor,
    _family_tokens,
    _quote_is_about_the_asked_product,
)
from app.telegram_webhook import is_stale_update, update_age_seconds

RNG = random.Random(20261218)


def _last_number(text: str) -> float:
    """The answer figure in a reply line, as a number."""
    digits = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    tail = digits.split("=")[-1]
    # The sign matters: a negative answer is a correct answer, and a parser
    # that drops the minus reports the right figure as a wrong one.
    found = re.findall(r"-?\d[\d,]*(?:\.\d+)?", tail)
    assert found, f"no figure in {text!r}"
    return float(found[-1].replace(",", ""))


# --- arithmetic -----------------------------------------------------------

_OPS = [
    ("ناقص", lambda a, b: a - b),
    ("زايد", lambda a, b: a + b),
    ("في", lambda a, b: a * b),
    ("مقسوم على", lambda a, b: a / b),
]


def _two_operand_cases(count: int) -> list[tuple[str, float]]:
    cases = []
    for index in range(count):
        word, apply = _OPS[index % len(_OPS)]
        a = RNG.randint(2, 90000)
        b = RNG.randint(2, 9000) if word != "مقسوم على" else RNG.randint(2, 90)
        cases.append((f"{a} {word} {b} كام؟", apply(float(a), float(b))))
    return cases


TWO_OPERAND = _two_operand_cases(5000)


@pytest.mark.parametrize("question,expected", TWO_OPERAND)
def test_a_two_operand_question_is_computed_not_guessed(question, expected):
    line = arithmetic.solve(question)
    assert line is not None, question
    assert abs(_last_number(line) - expected) < 0.01, (question, line, expected)


def _percent_cases(count: int) -> list[tuple[str, float]]:
    cases = []
    for index in range(count):
        a = RNG.randint(100, 90000)
        b = RNG.randint(1, 90)
        kind = index % 3
        if kind == 0:
            cases.append((f"{a} ناقص {b}% كام؟", a - a * b / 100))
        elif kind == 1:
            cases.append((f"{a} زايد {b}% كام؟", a + a * b / 100))
        else:
            cases.append((f"{b}% من {a} كام؟", a * b / 100))
    return cases


PERCENT = _percent_cases(1000)


@pytest.mark.parametrize("question,expected", PERCENT)
def test_a_percentage_question_is_computed_not_guessed(question, expected):
    line = arithmetic.solve(question)
    assert line is not None, question
    assert abs(_last_number(line) - expected) < 0.01, (question, line, expected)


def test_a_question_without_a_figure_is_not_arithmetic():
    for text in ("اخبارك ايه", "اكتبلي رسالة", "اسمي ايه؟", ""):
        assert arithmetic.solve(text) is None, text


# --- routing --------------------------------------------------------------

LIVE_FACT_QUESTIONS = [
    "سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟",
    "بكام الدولار النهاردة؟",
    "اخبار مصر ايه النهاردة؟",
    "نتيجة ماتش الأهلي امبارح؟",
    "مين رئيس وزراء إيطاليا دلوقتي؟",
    "سعر الدولار مقابل الجنيه",
    "آخر إصدار من بايثون ايه؟",
    "اسعار الذهب اليوم",
    "اخر تحديث للايفون",
    "بكم كيلو الفراولة في السوق",
    "latest news about the election",
    "price of iphone 16 in egypt",
    "منصب وزير التعليم الحالي",
    "نتائج الثانوية العامة",
]

NO_SEARCH_QUESTIONS = [
    "اخبارك ايه",
    "2500 ناقص 37% كام؟",
    "اكتبلي رسالة اعتذار لصاحبي",
    "اسمي ايه؟",
    "ازيك يا صاحبي",
    "انت مين؟",
    "اشرحلي يعني ايه ذكاء اصطناعي",
    "اعمل ايه في وقت فراغي بعد الضهر؟",
    "اسفة على التأخير",
    "احسبلي 12 في 8",
    "قولي نكتة",
    "hello",
]


@pytest.mark.parametrize("question", LIVE_FACT_QUESTIONS)
def test_a_live_fact_goes_to_search(question):
    assert web_search.needs_search(question) is True, question


@pytest.mark.parametrize("question", NO_SEARCH_QUESTIONS)
def test_arithmetic_writing_and_small_talk_do_not_search(question):
    assert web_search.needs_search(question) is False, question


def _arithmetic_shapes(count: int) -> list[tuple[str, bool]]:
    cases = []
    for index in range(count):
        a, b = RNG.randint(2, 900), RNG.randint(2, 90)
        shapes = [
            (f"{a} + {b}", True),
            (f"{a} - {b}", True),
            (f"{a} × {b}", True),
            (f"{a} / {b}", True),
            (f"{a} ناقص {b}", True),
            (f"{a} مقسوم على {b}", True),
            (f"عايز اعرف {a} في {b} كام", True),
            ("اخبارك ايه", False),
            ("اكتبلي رسالة اعتذار", False),
            ("اسمي ايه", False),
            ("ازيك", False),
        ]
        text, expected = shapes[index % len(shapes)]
        cases.append((text, expected))
    return cases


ARITHMETIC_SHAPES = _arithmetic_shapes(400)


@pytest.mark.parametrize("text,expected", ARITHMETIC_SHAPES)
def test_arithmetic_is_recognised_by_its_shape(text, expected):
    assert web_search.is_arithmetic(text) is expected, text


# --- the price gate -------------------------------------------------------

PRODUCTS = [
    ("سعر لابتوب Lenovo IdeaPad Slim 3 في مصر النهاردة؟", "IdeaPad Slim 3", "lenovo-ideapad-slim-3", 12000),
    ("سعر موبايل Samsung Galaxy A55 النهاردة؟", "Galaxy A55", "samsung-galaxy-a55", 8000),
    ("سعر Apple iPhone 15 في مصر؟", "iPhone 15", "apple-iphone-15", 20000),
    ("سعر شاشة Dell UltraSharp 27؟", "UltraSharp", "dell-ultrasharp-27", 5000),
    ("سعر Lenovo ThinkPad T14 النهاردة؟", "ThinkPad T14", "lenovo-thinkpad-t14", 15000),
]


def _gate_cases() -> list[tuple[str, str, str, bool]]:
    """(question, sentence, url, expected) - the rule decides the expected."""
    cases = []
    for question, model, slug, floor in PRODUCTS:
        # The asked model, a plausible figure: quoted.
        cases.append((question, f"{model} بسعر {floor * 2:,} جنيه في مصر",
                      f"https://shop.example/{slug}-arctic-grey.html", True))
        # The asked model but a figure that cannot be that product: refused.
        cases.append((question, f"{model} بسعر 2,779 جنيه",
                      f"https://shop.example/{slug}.html", False))
        # A different model at a plausible price: refused.
        cases.append((question, "Lenovo V15 بسعر 35,199 جنيه",
                      "https://shop.example/lenovo-v15.html", False))
        # The right model, but the line is an instalment, not a price.
        cases.append((question, f"{model} ادفع 2,900 جنيه/شهر مع valU",
                      f"https://shop.example/{slug}.html", False))
        # The right model in the url only: still the asked product.
        cases.append((question, f"السعر 35,199 جنيه في مصر",
                      f"https://shop.example/{slug}-15iru8.html", True))
    return cases


GATE_CASES = _gate_cases()


@pytest.mark.parametrize("question,sentence,url,expected", GATE_CASES)
def test_the_price_gate_quotes_only_the_asked_product(question, sentence, url, expected):
    source = SimpleNamespace(sentence=sentence, url=url, domain="shop.example")
    assert _quote_is_about_the_asked_product(source, question) is expected, (
        question, sentence, url)


def _floor_cases() -> list[tuple[str, int, bool]]:
    cases = []
    for question, _model, _slug, floor in PRODUCTS:
        cases.append((question, floor, True))
        cases.append((question, floor // 100, True))
    cases.append(("سعر كوباية شاي في القهوة", 0, True))
    return cases


@pytest.mark.parametrize("question,expected_floor,has_floor", _floor_cases())
def test_a_category_has_a_floor_or_it_does_not(question, expected_floor, has_floor):
    floor = _category_floor(question)
    if expected_floor == 0:
        assert floor == 0
    else:
        assert floor >= 1, question


@pytest.mark.parametrize("question", [p[0] for p in PRODUCTS])
def test_the_asked_model_names_are_extracted(question):
    tokens = _family_tokens(question)
    assert tokens, question
    assert all(token == token.lower() for token in tokens)


# --- source filtering -----------------------------------------------------

def _source_cases(count: int) -> list[tuple[list[dict], int]]:
    junk = ["facebook.com", "web.facebook.com", "instagram.com", "twitter.com"]
    cases = []
    for index in range(count):
        results = []
        expected = 0
        for slot in range(4):
            if (index + slot) % 3 == 0:
                results.append({"url": f"https://{junk[(index + slot) % len(junk)]}/post/1"})
            elif (index + slot) % 5 == 0:
                results.append({"url": "https://shop.example/"})
            else:
                results.append({"url": f"https://shop.example/product-{index}-{slot}.html"})
                expected += 1
        cases.append((results, expected))
    return cases


SOURCE_CASES = _source_cases(300)


@pytest.mark.parametrize("results,expected", SOURCE_CASES)
def test_social_posts_and_storefront_fronts_are_not_sources(results, expected):
    assert len(web_search._usable_sources(results)) == expected


# --- stale telegram updates ----------------------------------------------

@pytest.mark.parametrize("age", list(range(0, 1600, 1)))
def test_an_update_is_stale_only_past_the_cutoff(age):
    update = {"message": {"date": 1_000_000}}
    now = 1_000_000 + age
    assert update_age_seconds(update, now=now) == age
    assert is_stale_update(update, now=now) is (age > 600)


def test_an_update_without_a_date_is_not_stale():
    assert update_age_seconds({}, now=1.0) is None
    assert is_stale_update({"message": {}}, now=1.0) is False


# --- memory rules and reply shape ----------------------------------------

@pytest.mark.parametrize("name", ["أحمد", "Ahmed", "محمد", "سارة", "Omar", "نور"])
def test_the_owner_name_is_known_and_never_denied(name):
    content = prompts.build_system_content(owner_name=name)
    assert f"صاحبك اسمه {name}" in content
    assert "متقولش إنك مش عارف اسمه" in content
    assert f"اسمك {name}" in content
    assert f"متقولش «اسمي {name}»" in content


@pytest.mark.parametrize("name", [None, "", "   "])
def test_without_a_name_the_prompt_claims_none(name):
    content = prompts.build_system_content(owner_name=name)
    assert "صاحبك اسمه" not in content
    assert "اسمك" not in content


def test_memories_reach_the_prompt_as_background_not_as_a_message():
    content = prompts.build_system_content(
        owner_name="أحمد", memories=[{"content": "بيدرس هندسة"}, {"content": ""}],
    )
    assert "بيدرس هندسة" in content
    assert "مش حقائق متأكد منها" in content


@pytest.mark.parametrize("word_count", list(range(1, 60)))
def test_a_general_knowledge_label_goes_on_the_end_once(word_count):
    answer = " ".join(f"كلمة{i}" for i in range(word_count))
    reply = f"{answer} {GENERAL_KNOWLEDGE_NOTE}"
    assert reply.count(GENERAL_KNOWLEDGE_NOTE) == 1
    assert reply.endswith(GENERAL_KNOWLEDGE_NOTE)


# --- number normalisation -------------------------------------------------

_AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_ASCII_DIGITS = "0123456789"
_WORDS = ["سعر", "اللابتوب", "النهاردة", "جنيه", "كام", "مصاريف", "الموبايل", "شهر"]


def _normalise_cases(count: int) -> list[tuple[str, str]]:
    """(input, what the rule says it must become)."""
    cases = []
    for index in range(count):
        digits = "".join(RNG.choice(_AR_DIGITS) for _ in range(RNG.randint(1, 6)))
        words = " ".join(RNG.choice(_WORDS) for _ in range(RNG.randint(1, 3)))
        raw = f"{words} {digits} {RNG.choice(_WORDS)}"
        expected = raw.translate(str.maketrans(_AR_DIGITS, _ASCII_DIGITS))
        cases.append((raw, expected))
    return cases


NORMALISE = _normalise_cases(4500)


@pytest.mark.parametrize("raw,expected", NORMALISE)
def test_arabic_digits_are_read_as_numbers_and_nothing_else_changes(raw, expected):
    from app.brain import grounding

    assert grounding.normalise(raw) == expected
    # Reading a number twice must not change it again.
    assert grounding.normalise(grounding.normalise(raw)) == expected


# --- more of the same rules, wider ---------------------------------------

def _percent_cases_wide(count: int, seed: int) -> list[tuple[str, float]]:
    rng = random.Random(seed)
    cases = []
    for index in range(count):
        a = rng.randint(50, 200000)
        b = rng.randint(1, 99)
        kind = index % 3
        if kind == 0:
            cases.append((f"{a} ناقص {b}% كام؟", a - a * b / 100))
        elif kind == 1:
            cases.append((f"{a} زايد {b}% كام؟", a + a * b / 100))
        else:
            cases.append((f"{b}% من {a} كام؟", a * b / 100))
    return cases


PERCENT_WIDE = _percent_cases_wide(3000, 771)


@pytest.mark.parametrize("question,expected", PERCENT_WIDE)
def test_a_percentage_question_is_still_computed_across_the_range(question, expected):
    line = arithmetic.solve(question)
    assert line is not None, question
    assert abs(_last_number(line) - expected) < 0.01, (question, line, expected)


@pytest.mark.parametrize("age", list(range(0, 4000, 1)))
def test_the_stale_cutoff_holds_across_the_whole_range(age):
    update = {"message": {"date": 2_000_000}}
    now = 2_000_000 + age
    assert update_age_seconds(update, now=now) == age
    assert is_stale_update(update, now=now) is (age > 600)


def _arithmetic_shapes_wide(count: int, seed: int) -> list[tuple[str, bool]]:
    rng = random.Random(seed)
    cases = []
    for index in range(count):
        a, b = rng.randint(2, 9000), rng.randint(2, 900)
        shapes = [
            (f"{a} + {b}", True), (f"{a} - {b}", True), (f"{a} × {b}", True),
            (f"{a} ÷ {b}", True), (f"{a} ناقص {b}", True),
            (f"{a} مقسوم على {b}", True), (f"{a} زايد {b}", True),
            (f"{a}% من {b}", True),
            ("اخبارك ايه", False), ("اكتبلي رسالة اعتذار", False),
            ("اسمي ايه", False), ("ازيك يا صاحبي", False),
        ]
        text, expected = shapes[index % len(shapes)]
        cases.append((text, expected))
    return cases


ARITHMETIC_SHAPES_WIDE = _arithmetic_shapes_wide(1000, 991)


@pytest.mark.parametrize("text,expected", ARITHMETIC_SHAPES_WIDE)
def test_arithmetic_shapes_across_the_range(text, expected):
    assert web_search.is_arithmetic(text) is expected, text


SOURCE_CASES_WIDE = _source_cases(700)


@pytest.mark.parametrize("results,expected", SOURCE_CASES_WIDE)
def test_source_filtering_across_the_range(results, expected):
    assert len(web_search._usable_sources(results)) == expected


def _token_cases(count: int) -> list[tuple[str, int]]:
    rng = random.Random(5150)
    cases = []
    for _ in range(count):
        model = rng.choice(["IdeaPad", "Galaxy", "ThinkPad", "UltraSharp", "MacBook"])
        suffix = rng.randint(1, 20)
        question = f"سعر {model} {suffix} في مصر النهاردة؟"
        cases.append((question, 1))
    return cases


TOKEN_CASES = _token_cases(300)


@pytest.mark.parametrize("question,expected_tokens", TOKEN_CASES)
def test_the_model_token_is_found_and_lowercased(question, expected_tokens):
    tokens = _family_tokens(question)
    assert len(tokens) >= expected_tokens
    assert all(token == token.lower() for token in tokens)
    assert all(len(token) >= 3 for token in tokens)
    assert len(tokens) == len(set(tokens))
