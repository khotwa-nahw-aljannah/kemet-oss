"""طلبات الأدوات من الكلام العادي — قراءة بس، وبلا موديل."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import tool_intent


def test_the_time_question_maps_to_the_time_tool():
    assert tool_intent.detect("الساعة كام دلوقتي؟") == ("time.now", {"timezone": "Africa/Cairo"})


def test_a_calculation_maps_to_the_calculator():
    name, payload = tool_intent.detect("احسب 12*8+3")
    assert name == "math.calc"
    assert payload["expression"] == "12*8+3"


def test_a_search_request_uses_the_general_engine():
    """«ابحث عن X» طلب بحث عام: بيروح لمحرك البحث العام مش لويكيبيديا بس.

    ده تغيير سلوك مقصود بعد ما اتركّب `web.search` (DuckDuckGo lite): البحث
    العام أوسع، وويكيبيديا بقت مصدر من ضمن مصادره. الطلب الصريح لويكيبيديا
    لسه بيروح لويكيبيديا (الاختبار اللي تحت).
    """
    name, payload = tool_intent.detect("ابحث عن كليوباترا")
    assert name == "web.search"
    assert payload["query"] == "كليوباترا"


def test_a_wikipedia_specific_request_still_goes_to_wikipedia():
    name, payload = tool_intent.detect("ابحث في ويكيبيديا عن كليوباترا")
    assert name == "web.wikipedia"
    assert payload["query"] == "كليوباترا"


def test_days_until_a_date_needs_a_real_date():
    assert tool_intent.detect("باقي كام يوم على 2026-12-25")[0] == "time.until"
    assert tool_intent.detect("باقي كام يوم على الامتحان") is None


def test_ordinary_chat_is_not_a_tool_request():
    for text in ["ازيك يا كيميت", "اشرحلي الفصل التاني", "مش فاهم حاجة", ""]:
        assert tool_intent.detect(text) is None


def test_the_answer_is_the_tool_message_in_arabic():
    answer = asyncio.run(tool_intent.handle("احسب 12*8+3"))

    assert answer is not None
    assert "99" in answer


def test_a_failed_tool_still_answers_in_arabic():
    answer = asyncio.run(tool_intent.handle("احسب 7/0"))

    assert answer is not None
    assert "7/0" in answer
    assert "Traceback" not in answer


def test_ordinary_chat_gets_no_tool_answer():
    assert asyncio.run(tool_intent.handle("ازيك يا كيميت")) is None


class _FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class _FakeBrain:
    """بيلقط المسودة بدل ما يكتب في القاعدة."""
    drafts: list = []

    def __init__(self, session, settings=None):
        pass

    async def _create_draft(self, **kwargs):
        _FakeBrain.drafts.append(kwargs)
        return {"status": "drafted", "outbox_id": "o1"}

    async def _auto_approve_own_chat(self, draft, recipient_id=None):
        _FakeBrain.drafts[-1]["approved"] = True


def test_a_time_question_from_the_chat_becomes_the_tool_answer(monkeypatch):
    """الرسالة الحقيقية: «الساعة كام» بترجع وقت حقيقي، مش رد موديل."""
    from app import whatsapp_webhook

    _FakeBrain.drafts = []
    monkeypatch.setattr(whatsapp_webhook, "BrainService", _FakeBrain)

    item = {
        "account": {"id": "acc-1", "owner_id": "own-1"},
        "provider": "whatsapp",
        "provider_message_id": "msg-1",
        "recipient_id": "201000000000",
        "inbound_text": "الساعة كام دلوقتي؟",
    }

    counts = asyncio.run(
        whatsapp_webhook.draft_replies_for_inbound(
            lambda: _FakeSession(), settings=object(), items=[item]
        )
    )

    assert counts["drafted"] == 1
    assert len(_FakeBrain.drafts) == 1
    body = _FakeBrain.drafts[0]["text_body"]
    assert "بتوقيت" in body
    assert _FakeBrain.drafts[0].get("approved") is True


def test_a_voice_transcript_never_triggers_a_tool(monkeypatch):
    """نص تحويل الصوت مايشغّلش أداة: الكلمة ممكن تكون اتسمعت غلط."""
    from app import whatsapp_webhook

    _FakeBrain.drafts = []
    monkeypatch.setattr(whatsapp_webhook, "BrainService", _FakeBrain)

    item = {
        "account": {"id": "acc-1", "owner_id": "own-1"},
        "provider": "whatsapp",
        "provider_message_id": "msg-2",
        "recipient_id": "201000000000",
        "inbound_text": "الساعة كام",
        "inbound_source": "voice_transcript",
    }
    monkeypatch.setattr(
        whatsapp_webhook, "needs_confirmation", lambda item: True
    )
    monkeypatch.setattr(
        _FakeBrain, "draft_for_inbound",
        lambda self, **kwargs: {"status": "drafted"}, raising=False,
    )

    asyncio.run(
        whatsapp_webhook.draft_replies_for_inbound(
            lambda: _FakeSession(), settings=object(), items=[item]
        )
    )

    assert _FakeBrain.drafts == []          # مفيش مسودة من الأداة


def test_egyptian_phrasings_are_understood():
    assert tool_intent.detect("الساعه كام")[0] == "time.now"
    assert tool_intent.detect("إيه الوقت دلوقتي")[0] == "time.now"
    assert tool_intent.detect("احسبلي 15*4")[0] == "math.calc"
    assert tool_intent.detect("دورلي على نيوتن")[0] == "web.search"


def test_a_bare_min_question_is_not_a_summary_request():
    """«مين قال كده؟» كلام عادي — مش طلب ملخص مقالة."""
    assert tool_intent.detect("مين قال كده؟") is None
    assert tool_intent.detect("مين اللي عمل كده") is None
    assert tool_intent.detect("مين هو اللي قال كده") is not None   # ده طلب صريح


# ---- مسائل مكتوبة بالكلام (اتكشفت بالـeval) --------------------------------
def test_arabic_indic_digits_are_converted():
    name, payload = tool_intent.detect("احسب ٨+٣*١٢")
    assert name == "math.calc"
    assert payload["expression"] == "8+3*12"


def test_square_root_in_words():
    assert tool_intent.detect("جذر 144 كام؟") == ("math.calc", {"expression": "144**0.5"})


def test_power_in_words():
    assert tool_intent.detect("احسب 2 أس 10") == ("math.calc", {"expression": "2**10"})


def test_percentage_of_a_number():
    assert tool_intent.detect("احسب 15% من 800") == (
        "math.calc", {"expression": "800*15/100"})


def test_two_step_percentage_then_subtract():
    assert tool_intent.detect("احسب 20% من 450 وبعدين اطرح 30") == (
        "math.calc", {"expression": "450*20/100-30"})


def test_bare_who_is_a_summary_request():
    assert tool_intent.detect("مين كليوباترا؟") == (
        "web.wiki_summary", {"title": "كليوباترا"})


def test_today_date_is_a_time_request():
    assert tool_intent.detect("تاريخ النهاردة ايه؟")[0] == "time.now"


def test_word_count_reads_the_text_the_user_gave():
    name, payload = tool_intent.detect("عد كلمات: أنا بحب الكيمياء جدا")
    assert name == "text.wordcount"
    assert payload["text"] == "أنا بحب الكيمياء جدا"


def test_general_search_goes_to_the_web_engine_not_just_wikipedia():
    assert tool_intent.detect("ابحث عن كليوباترا")[0] == "web.search"


def test_a_wikipedia_request_with_the_longer_phrasing_still_works():
    assert tool_intent.detect("ابحث في ويكيبيديا عن الأزهر") == (
        "web.wikipedia", {"query": "الأزهر", "limit": 3})


def test_money_word_problem_is_a_calculation():
    """«معايا ٢٥٠ وصرفت ٣٧ و٨٥، فاضل كام؟» — مسألة كلامية ليها تعبير."""
    assert tool_intent.detect("لو معايا 250 جنيه وصرفت 37 و85، فاضل كام؟") == (
        "math.calc", {"expression": "250-37-85"})


def test_money_word_problem_with_three_expenses():
    assert tool_intent.detect("معايا 500 وصرفت 120 و80 و30 الباقي كام") == (
        "math.calc", {"expression": "500-120-80-30"})


def test_money_words_without_a_start_amount_are_not_guessed():
    assert tool_intent.detect("صرفت 37 و85، فاضل كام؟") is None


def test_a_subject_word_keeps_the_calendar_word_with_the_book():
    """«التقويم» معناها التقويم الدراسي لو جنبها مادة."""
    from app import tool_intent

    assert tool_intent.detect("اشرحلي التقويم في الكيمياء") is None
    assert tool_intent.detect("التقويم في درس الأحياء") is None


def test_a_plain_calendar_question_still_reaches_the_calendar():
    from app import tool_intent

    detected = tool_intent.detect("مواعيدي بكرة")
    assert detected and detected[0] == "assistant.calendar"
