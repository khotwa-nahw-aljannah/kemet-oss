"""توجيه الأدوات الحتمية بعد قاعدة المزاج: «حوّل» و«الفرق بين» لازم يوصلوا.

قاعدة المزاج بترفض الطلبات الطويلة أو اللي فيها شرط، فالحالتين دول لازم
يتحسبوا قبل البوابة: الصياغة نفسها طلب، والحساب من كود مش من موديل.
"""

from __future__ import annotations

from app import tool_intent


def test_a_unit_conversion_routes_even_with_a_long_phrase():
    assert tool_intent.detect("حوّل ٥ كم لميل") == (
        "units.convert", {"value": "5", "from": "كم", "to": "ميل"})
    # صياغة أطول من ست كلمات: قاعدة المزاج كانت هتخليها محادثة
    assert tool_intent.detect("حوّل ٣ لتر لمليلتر لو سمحت") == (
        "units.convert", {"value": "3", "from": "لتر", "to": "مليلتر"})


def test_the_days_between_two_dates_routes():
    assert tool_intent.detect("الفرق بين 2026-12-16 و 2027-01-01 كام يوم") == (
        "dates.diff", {"start": "2026-12-16", "end": "2027-01-01"})


def test_a_date_difference_without_two_dates_is_not_a_tool_call():
    assert tool_intent.detect("الفرق بين الرأيين في المسألة") is None


def test_my_appointments_still_route_after_the_mood_rule():
    assert tool_intent.detect("مواعيدي النهاردة ايه") == (
        "assistant.calendar", {"days": 1})
    assert tool_intent.detect("عندي ايه في الوارد") == (
        "assistant.inbox", {"limit": 5, "query": ""})


def test_a_remark_that_merely_mentions_the_calendar_is_chat():
    assert tool_intent.detect(
        "النهاردة كان يوم طويل في التقويم ومش عارف أعمل ايه") is None


def test_the_calculator_still_names_division_by_zero():
    import asyncio

    answer = asyncio.run(tool_intent.handle("احسب 7/0"))

    assert answer is not None
    assert "7/0" in answer
    assert "صفر" in answer
