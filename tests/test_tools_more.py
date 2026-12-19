"""أدوات حتمية ومصادر عربية مجانية: تحويل وحدات، فرق تواريخ، مسودة موعد، ويكي تابعة."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from app import tool_executor, tool_intent, tools_more

CAIRO = ZoneInfo("Africa/Cairo")


# --- تحويل الوحدات ---------------------------------------------------------


def test_kilometres_to_miles_is_computed_not_guessed():
    value, line = tools_more.convert_units(5, "كم", "ميل")

    assert round(value, 3) == 3.107
    assert "5 كم = 3.106856 ميل" == line


def test_an_egyptian_feddan_converts_to_square_metres():
    value, _line = tools_more.convert_units(2, "فدان", "م2")

    assert round(value, 2) == 8401.67


def test_temperature_is_converted_with_the_real_formula():
    assert tools_more.convert_units(100, "c", "f")[0] == 212
    assert tools_more.convert_units(32, "فهرنهايت", "c")[0] == 0
    assert round(tools_more.convert_units(0, "c", "k")[0], 2) == 273.15


def test_an_unknown_unit_is_refused_with_a_clear_line():
    with pytest.raises(tools_more.ToolFailure) as error:
        tools_more.convert_units(1, "ذراع", "متر")

    assert "مش معروفة" in str(error.value)


def test_two_different_kinds_are_not_converted():
    with pytest.raises(tools_more.ToolFailure) as error:
        tools_more.convert_units(1, "كجم", "لتر")

    assert "مش من نفس النوع" in str(error.value)


def test_a_whole_result_is_shown_without_a_fake_decimal():
    _value, line = tools_more.convert_units(1000, "متر", "كم")

    assert line == "1000 متر = 1 كم"


# --- التواريخ --------------------------------------------------------------


def test_relative_words_are_understood():
    today = datetime.now(CAIRO).date()

    assert tools_more.parse_date("النهاردة") == today
    assert tools_more.parse_date("بكرة") == date.fromordinal(today.toordinal() + 1)
    assert tools_more.parse_date("امبارح") == date.fromordinal(today.toordinal() - 1)


def test_three_date_formats_are_accepted():
    assert tools_more.parse_date("2026-12-31") == date(2026, 12, 31)
    assert tools_more.parse_date("31/12/2026") == date(2026, 12, 31)
    assert tools_more.parse_date("31-12-2026") == date(2026, 12, 31)


def test_a_bad_date_says_how_to_write_it():
    with pytest.raises(tools_more.ToolFailure) as error:
        tools_more.parse_date("بعد بكرة كمان يومين")

    assert "2026-12-31" in str(error.value)


def test_the_difference_counts_days_and_weeks():
    result = tools_more.date_diff(date(2026, 12, 16), date(2027, 1, 1))

    assert result["days"] == 16
    assert result["weeks"] == 2 and result["remainder_days"] == 2
    assert result["text"] == "16 يوم بعد (2 أسبوع و2 يوم)."


def test_a_past_date_is_reported_as_before_not_after():
    result = tools_more.date_diff(date(2026, 12, 16), date(2026, 12, 10))

    assert result["days"] == -6
    assert "قبل" in result["text"]


def test_the_weekday_is_named_in_arabic():
    # ١٦ ديسمبر ٢٠٢٦ = الأربعاء
    result = tools_more.date_diff(date(2026, 12, 16), date(2026, 12, 17))

    assert result["weekday_start"] == "الأربعاء"
    assert result["weekday_end"] == "الخميس"


# --- مسودة الموعد ----------------------------------------------------------


def test_the_draft_carries_a_real_ics_and_a_google_link():
    draft = tools_more.event_draft(title="مراجعة رياضة", day="2026-12-17",
                                   start="18:30", minutes=90,
                                   location="البيت")

    assert draft["ics"].startswith("BEGIN:VCALENDAR")
    assert "DTSTART:20261217T183000" in draft["ics"]
    assert "DTEND:20261217T200000" in draft["ics"]
    assert "SUMMARY:مراجعة رياضة" in draft["ics"]
    assert draft["google_link"].startswith("https://calendar.google.com/calendar/render?")
    assert "action=TEMPLATE" in draft["google_link"]
    assert "ctz=Africa%2FCairo" in draft["google_link"]


def test_the_draft_says_it_does_not_write_to_his_calendar():
    draft = tools_more.event_draft(title="مكالمة", day="بكرة", start="10:00")

    assert draft["needs_approval"] is True
    assert "مش هضيفها" in draft["text"]


def test_a_bad_start_time_is_refused():
    with pytest.raises(tools_more.ToolFailure):
        tools_more.event_draft(title="x", day="بكرة", start="25:99")


def test_the_draft_speaks_the_weekday_and_the_hours():
    draft = tools_more.event_draft(title="درس", day="2026-12-17", start="9:00",
                                   minutes=60)

    assert "الخميس 2026-12-17" in draft["when"]
    assert "09:00" in draft["when"] and "10:00" in draft["when"]


# --- ويكي تابعة ------------------------------------------------------------


class _Response:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class _Client:
    def __init__(self, response):
        self.response = response
        self.urls: list[str] = []

    async def get(self, url, **kwargs):
        self.urls.append(url)
        return self.response

    async def aclose(self):
        return None


async def test_wiktionary_returns_titles_and_links():
    payload = {"query": {"search": [
        {"title": "كتاب", "snippet": "الكِتاب <span class=\"searchmatch\">مصدر</span>"},
    ]}}
    client = _Client(_Response(200, payload))

    result = await tools_more.sister_search("wiktionary", "كتاب", client=client)

    assert result["ok"] is True
    assert result["results"][0]["title"] == "كتاب"
    assert result["results"][0]["url"] == "https://ar.wiktionary.org/wiki/%D9%83%D8%AA%D8%A7%D8%A8"
    assert "<span" not in result["results"][0]["snippet"]
    assert "ar.wiktionary.org" in client.urls[0]


async def test_an_empty_search_says_so_instead_of_inventing_an_entry():
    client = _Client(_Response(200, {"query": {"search": []}}))

    result = await tools_more.sister_search("wikiquote", "كلمة مش موجودة", client=client)

    assert result["ok"] is False
    assert "مالقيتش" in result["text"]


async def test_a_dead_site_gives_one_clean_line():
    client = _Client(_Response(503, {}))

    with pytest.raises(tools_more.ToolFailure) as error:
        await tools_more.sister_search("wikisource", "قصيدة", client=client)

    assert "503" in str(error.value)


async def test_an_unknown_site_is_refused():
    with pytest.raises(tools_more.ToolFailure):
        await tools_more.sister_search("twitter", "حاجة")


# --- التسجيل والتوجيه ------------------------------------------------------


def test_the_new_tools_are_registered_and_read_only():
    catalogue = {item["name"]: item for item in tool_executor.catalogue()}

    for name in ("units.convert", "dates.diff", "calendar.draft", "wiki.sister"):
        assert catalogue[name]["read_only"] is True


async def test_the_units_tool_runs_end_to_end():
    result = await tool_executor.execute("units.convert",
                                         {"value": 3, "from": "لتر", "to": "مل"})

    assert result["ok"] is True
    assert result["value"] == 3000
    assert "3000" in result["text"]


async def test_a_bad_unit_through_the_tool_raises_a_clear_tool_error():
    with pytest.raises(tool_executor.ToolError):
        await tool_executor.execute("units.convert",
                                    {"value": 1, "from": "ذراع", "to": "متر"})


async def test_the_calendar_draft_tool_returns_the_link():
    result = await tool_executor.execute(
        "calendar.draft", {"title": "مراجعة", "date": "2026-12-17", "start": "18:00"})

    assert result["ok"] is True
    assert result["google_link"].startswith("https://calendar.google.com/")


def test_asking_to_convert_a_unit_routes_to_the_tool():
    assert tool_intent.detect("حوّل ٥ كم لميل") == (
        "units.convert", {"value": "5", "from": "كم", "to": "ميل"})


def test_asking_for_the_days_between_two_dates_routes_to_the_tool():
    assert tool_intent.detect("الفرق بين 2026-12-16 و 2027-01-01 كام يوم") == (
        "dates.diff", {"start": "2026-12-16", "end": "2027-01-01"})
