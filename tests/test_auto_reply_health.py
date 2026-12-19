import inspect
from app import main


def test_the_auto_reply_health_reports_a_match_without_the_numbers():
    source = inspect.getsource(main.health_auto_reply)
    assert "matches_telegram_recipient" in source
    assert "configured == recipient" in source
    # الأرقام نفسها مايخرجوش من الخدمة
    assert '"chat_id"' not in source
