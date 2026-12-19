"""مجمّع الاتصالات لازم يستوعب فصل كامل، والانتظار يفشل بسرعة.

١٧ ديسمبر ٢٠٢٦: الإجابة بتحجز اتصال طول الستريم، والمجمّع ١٠ + ١٠، وانتظار
٣٠ ثانية — فتسجيل حساب وقف ٣٠.٥ث وبعدها ٥٠٠.

الملف بيتقري كنص مش كـimport: pydantic مش موجود في بيئة التست، و`app.config`
بيستورده.
"""
import pathlib
import re

SOURCE = (pathlib.Path(__file__).resolve().parent.parent / "app" / "config.py").read_text(
    encoding="utf-8")


def _default(name: str) -> int:
    match = re.search(rf"{name}: int = Field\(default=(\d+)", SOURCE)
    assert match, f"{name} مش موجود في app/config.py"
    return int(match.group(1))


def test_the_pool_holds_a_class_not_ten_students():
    assert _default("database_pool_size") >= 20
    assert _default("database_max_overflow") >= 20


def test_a_starved_request_fails_fast_instead_of_hanging_thirty_seconds():
    assert _default("database_pool_timeout_seconds") <= 10
