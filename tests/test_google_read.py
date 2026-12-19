"""جوجل في كيميت: قراءة تقويم من ICS، وقراءة جيميل بالـIMAP — من غير أي مفتاح مدفوع."""

from __future__ import annotations

from datetime import datetime, timezone
from email.message import EmailMessage
from zoneinfo import ZoneInfo

import pytest

from app import google_read, tool_executor, tool_intent

CAIRO = ZoneInfo("Africa/Cairo")

ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Google Inc//Google Calendar 70.9054//EN
BEGIN:VEVENT
UID:one@google.com
SUMMARY:حصة رياضيات
LOCATION:سنتر النور\\, الدور التاني
DTSTART;TZID=Africa/Cairo:20261217T090000
DTEND;TZID=Africa/Cairo:20261217T110000
DESCRIPTION:مراجعة التفاضل
END:VEVENT
BEGIN:VEVENT
UID:two@google.com
SUMMARY:مكالمة مع مستر خالد
DTSTART:20261217T140000Z
DTEND:20261217T143000Z
END:VEVENT
BEGIN:VEVENT
UID:three@google.com
SUMMARY:يوم امتحان العربي
DTSTART;VALUE=DATE:20261218
END:VEVENT
BEGIN:VEVENT
UID:far@google.com
SUMMARY:حاجة بعيدة
DTSTART;TZID=Africa/Cairo:20270101T090000
END:VEVENT
END:VCALENDAR
"""


def test_the_calendar_is_read_with_local_times_and_escaped_commas():
    events = google_read.parse_ics(ICS)

    first = events[0]
    assert first.summary == "حصة رياضيات"
    assert first.location == "سنتر النور, الدور التاني"      # الفاصلة اتفكّت
    assert first.start == datetime(2026, 12, 17, 9, 0, tzinfo=CAIRO)
    assert first.start.astimezone(CAIRO).hour == 9


def test_a_utc_event_is_shown_in_the_students_clock():
    events = google_read.parse_ics(ICS)
    call = [event for event in events if "مكالمة" in event.summary][0]

    assert call.start.astimezone(CAIRO).hour == 16       # 14:00Z = 16:00 بالقاهرة


def test_an_all_day_event_is_marked_all_day():
    events = google_read.parse_ics(ICS)
    exam = [event for event in events if "امتحان" in event.summary][0]

    assert exam.all_day is True
    assert "يوم كامل" in exam.line(CAIRO)


def test_events_come_back_in_order():
    events = google_read.parse_ics(ICS)
    starts = [event.start for event in events]

    assert starts == sorted(starts)


async def test_the_window_only_shows_the_coming_week(monkeypatch):
    now = datetime(2026, 12, 17, 8, 0, tzinfo=CAIRO)

    async def fake_fetch(url, **_kwargs):
        return ICS

    monkeypatch.setattr(google_read, "fetch_ics", fake_fetch)

    events = await google_read.calendar_events(
        days=2, now=now, url="https://example.invalid/x.ics")

    assert [event.summary for event in events][:2] == ["حصة رياضيات", "مكالمة مع مستر خالد"]
    assert all("بعيدة" not in event.summary for event in events)


class _Response:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


class _Client:
    def __init__(self, response):
        self.response = response
        self.urls: list[str] = []

    async def get(self, url, **_kwargs):
        self.urls.append(url)
        return self.response

    async def aclose(self):
        return None


async def test_a_bad_link_says_so_instead_of_returning_an_empty_calendar():
    client = _Client(_Response(404))

    with pytest.raises(google_read.GoogleReadError) as error:
        await google_read.fetch_ics("https://example.invalid/old.ics", client=client)

    assert "404" in str(error.value)


async def test_no_calendar_link_is_a_clear_message_not_a_crash():
    with pytest.raises(google_read.GoogleReadError) as error:
        await google_read.fetch_ics("")

    assert "ICS" in str(error.value)


def _raw_message() -> bytes:
    message = EmailMessage()
    message["Subject"] = "تقرير المدرسة"
    message["From"] = "المدرسة <school@example.com>"
    message["Date"] = "Wed, 16 Dec 2026 09:30:00 +0200"
    message.set_content("الامتحان يوم السبت الساعة ٩.")
    return message.as_bytes()


def test_a_message_is_parsed_into_the_fields_we_show():
    parsed = google_read.parse_message(_raw_message())

    assert parsed["subject"] == "تقرير المدرسة"
    assert "school@example.com" in parsed["from"]
    assert parsed["snippet"].startswith("الامتحان يوم السبت")
    assert parsed["date"].startswith("2026-12-16")


class _FakeImap:
    """IMAP وهمي بيسجّل كل أمر — عشان نتأكد إن مفيش أمر بيكتب."""

    def __init__(self, raw: bytes):
        self.raw = raw
        self.commands: list[tuple[str, tuple]] = []

    def select(self, mailbox, readonly=False):
        self.commands.append(("select", (mailbox, readonly)))
        return "OK", [b"1"]

    def search(self, charset, criteria):
        self.commands.append(("search", (charset, criteria)))
        return "OK", [b"1"]

    def fetch(self, message_id, what):
        self.commands.append(("fetch", (message_id, what)))
        return "OK", [(b"1 (RFC822 {123}", self.raw)]

    def close(self):
        self.commands.append(("close", ()))

    def logout(self):
        self.commands.append(("logout", ()))


async def test_the_inbox_is_opened_read_only_and_never_written():
    connection = _FakeImap(_raw_message())
    config = google_read.InboxConfig("ahmed@example.com", "app-password")

    messages = await google_read.inbox_search(config=config, connection=connection)

    assert messages[0]["subject"] == "تقرير المدرسة"
    assert ("select", ("INBOX", True)) in connection.commands
    forbidden = {"store", "append", "copy", "expunge", "move", "create", "delete"}
    assert not [name for name, _ in connection.commands if name in forbidden]


async def test_no_gmail_credentials_is_a_clear_message(monkeypatch):
    monkeypatch.setattr(google_read, "inbox_config", lambda: None)

    with pytest.raises(google_read.GoogleReadError) as error:
        await google_read.inbox_search()

    assert "كلمة سر تطبيق" in str(error.value)


async def test_the_password_never_shows_up_in_a_repr():
    config = google_read.InboxConfig("ahmed@example.com", "super-secret")

    assert "super-secret" not in repr(config)


def test_writing_to_the_calendar_is_off_and_a_draft_says_so():
    draft = google_read.event_draft(
        "مراجعة", datetime(2026, 12, 18, 18, 0, tzinfo=CAIRO))

    assert google_read.WRITE_ENABLED is False
    assert draft["needs_approval"] is True
    assert draft["blocked_reason"]
    assert google_read.write_enabled() is False


def test_the_calendar_and_inbox_tools_are_registered_as_read_only():
    catalogue = {tool["name"]: tool for tool in tool_executor.catalogue()}

    assert catalogue["assistant.calendar"]["read_only"] is True
    assert catalogue["assistant.inbox"]["read_only"] is True
    # ولا أداة كتابة اتسجّلت في القايمة اللي المستخدم بيشوفها
    assert "assistant.calendar_write" not in catalogue


async def test_the_calendar_tool_returns_the_events_it_read(monkeypatch):
    async def fake_events(days=7, **_kwargs):
        return [google_read.Event(summary="حصة كيمياء",
                                  start=datetime(2026, 12, 17, 9, 0, tzinfo=CAIRO))]

    monkeypatch.setattr(google_read, "calendar_events", fake_events)

    result = await tool_executor.execute("assistant.calendar", {"days": 1})

    assert result["ok"] is True
    assert "حصة كيمياء" in result["text"]
    assert result["events"][0]["summary"] == "حصة كيمياء"


async def test_an_unconfigured_calendar_raises_a_clear_tool_error(monkeypatch):
    async def broken(**_kwargs):
        raise google_read.GoogleReadError("مفيش تقويم مربوط")

    monkeypatch.setattr(google_read, "calendar_events", broken)

    with pytest.raises(tool_executor.ToolError):
        await tool_executor.execute("assistant.calendar", {})


def test_asking_about_my_day_routes_to_the_calendar():
    assert tool_intent.detect("مواعيدي النهاردة ايه") == (
        "assistant.calendar", {"days": 1})
    assert tool_intent.detect("ايه عندي في الوارد") == (
        "assistant.inbox", {"limit": 5, "query": ""})
