"""رجريشن: اسمان مختلفان لوظيفتين مختلفتين في نفس الموديول.

قبل الإصلاح كان فيه تعريفين لـ`_retry_after_seconds`، والتاني بيغطّي الأول،
فكل استدعاء بيمرّر هيدر Retry-After كان بيرمي
`TypeError: missing 1 required positional argument: 'attempt'` — وكل ردود
الموديل على اللايف كانت بتفشل بسبب ده.
"""

import re
from pathlib import Path

from app.brain import client


def test_the_header_parser_takes_one_value():
    assert client._retry_after_header("7") == 7.0
    assert client._retry_after_header(None) is None
    assert client._retry_after_header("not-a-number") is None


def test_the_wait_calculator_takes_a_message_and_an_attempt():
    assert client._retry_after_seconds("try again in 3s", 0) == 3.5
    assert client._retry_after_seconds("", 0) == 2.0


def test_no_function_is_defined_twice_in_the_client_module():
    source = Path(client.__file__).read_text(encoding="utf-8")
    names = re.findall(r"^def ([A-Za-z_][A-Za-z0-9_]*)", source, re.MULTILINE)
    duplicates = {name for name in names if names.count(name) > 1}
    assert duplicates == set(), f"دوال معرّفة أكتر من مرة: {duplicates}"


def test_the_provider_error_path_uses_the_header_parser():
    source = Path(client.__file__).read_text(encoding="utf-8")
    assert "_retry_after_header(" in source
    providers = Path(client.__file__).resolve().parent.parent / "providers.py"
    assert "_retry_after_header(" in providers.read_text(encoding="utf-8")
