"""طلب التذكير من الشات: «فكرني بعد ساعة أتصل بأمي».

١٨ ديسمبر ٢٠٢٦ — قرار أحمد: كيميت مساعد عام مش بوت مذاكرة. القياس الحي على
`a63bf6a`: الطلب ده رجع «مفيش مصدر موثوق للسؤال ده عندي دلوقتي».
"""

from datetime import datetime
import pytest

from app.brain import reminder_intent


NOW = datetime(2026, 12, 18, 13, 0)


def test_a_relative_reminder_is_understood():
    parsed = reminder_intent.parse("فكرني بعد ساعة أتصل بأمي", now=NOW)
    assert parsed is not None
    assert parsed["when"] == datetime(2026, 12, 18, 14, 0)
    assert parsed["what"] == "أتصل بأمي"


def test_half_an_hour_and_arabic_digits():
    assert reminder_intent.parse("فكرني بعد نص ساعة", now=NOW)["when"] == datetime(2026, 12, 18, 13, 30)
    assert reminder_intent.parse("ذكرني بعد ١٠ دقايق أشرب ميه", now=NOW)["when"] == datetime(2026, 12, 18, 13, 10)


def test_a_clock_time_that_has_passed_today_means_the_next_one():
    """«فكرني الساعة ٥» الساعة ١ الضهر = ٥ العصر، مش ٥ الفجر بكره."""
    assert reminder_intent.parse("فكرني الساعة ٥", now=NOW)["when"] == datetime(2026, 12, 18, 17, 0)


def test_tomorrow_is_kept_and_not_left_in_the_text():
    parsed = reminder_intent.parse("فكرني بكره الساعة ٧ أروح الجيم", now=NOW)
    assert parsed["when"] == datetime(2026, 12, 19, 7, 0)
    assert "بكره" not in parsed["what"]
    assert "أروح الجيم" in parsed["what"]


def test_a_reminder_without_a_time_asks_instead_of_guessing():
    parsed = reminder_intent.parse("فكرني", now=NOW)
    assert parsed["needs_time"] is True
    assert "قولي الساعة" in reminder_intent.confirm_text(parsed)


def test_an_ordinary_question_is_not_a_reminder():
    assert reminder_intent.parse("إيه عاصمة كندا؟", now=NOW) is None


def test_the_confirmation_carries_the_local_time():
    text = reminder_intent.confirm_text(
        reminder_intent.parse("فكرني بعد ساعة أتصل بأمي", now=NOW), "Africa/Cairo")
    assert "18/12" in text and "14:00" in text and "أتصل بأمي" in text


@pytest.mark.asyncio
async def test_new_account_reminder_uses_cairo_even_on_a_utc_host(db_session_factory):
    from datetime import timezone
    from uuid import uuid4

    from sqlalchemy import text

    from app.reminders import ReminderRepository

    owner = uuid4()
    async with db_session_factory() as session:
        await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner})
        await session.commit()
        now = datetime.now(timezone.utc)
        receipt = await reminder_intent.handle(
            session, owner, "فكرني بعد ساعة أتصل بأمي", now=now,
        )
        assert "هيوصلك هنا في التطبيق" in receipt
        rows = await ReminderRepository(session).list(owner_id=owner)
        assert len(rows) == 1
        assert rows[0]["provider"] == "app"
        assert abs((rows[0]["next_fire_at"] - now).total_seconds() - 3600) < 1
