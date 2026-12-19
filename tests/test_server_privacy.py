"""السيرفر مش بيقرا بيانات شخصية: حمولة نظيفة، ومسح بعد التنفيذ."""
from __future__ import annotations

import pytest

from kemet_ext import server_privacy as sp


def test_phone_numbers_are_stripped_from_the_payload():
    payload = sp.build("ابعت رسالة لـ+201000000000")
    assert "01000000000" not in payload.task_text
    assert "[رقم]" in payload.task_text


def test_emails_and_handles_are_stripped():
    payload = sp.build("كلم ahmed@example.com أو @ahmed_91")
    assert "ahmed@example.com" not in payload.task_text
    assert "@ahmed_91" not in payload.task_text


def test_an_identity_key_in_the_params_is_refused():
    with pytest.raises(sp.ServerPrivacyError):
        sp.build("ابحث", {"user_id": "42"})


def test_a_clean_payload_passes_the_identity_check():
    payload = sp.build("ابحث عن سعر الكتاب", {"max_results": "5"})
    sp.assert_no_identity(payload)


def test_the_payload_is_purged_after_execution():
    payload = sp.build("ابحث عن سعر الكتاب")
    out = sp.purge(payload)
    assert out["purged"] is True
    assert payload.task_text == "" and payload.params == {}


def test_a_file_task_belongs_on_the_device():
    assert sp.needs_device("لخّص ملفي اللي على الجهاز") is True
    assert sp.needs_device("ابحث عن سعر الكتاب") is False


def test_only_the_snippet_travels_not_the_file():
    text = "مقدمة طويلة " * 50 + "الفقرة المطلوبة عن الطاقة " + "خاتمة " * 50
    snippet = sp.snippet_for_server(text, query="الطاقة", window=200)
    assert "الطاقة" in snippet
    assert len(snippet) <= 200


def test_a_server_table_with_a_personal_column_is_refused():
    sp.assert_server_schema(("id", "task_text", "status"))
    with pytest.raises(sp.ServerPrivacyError):
        sp.assert_server_schema(("id", "phone"))


def test_the_statement_is_explicit():
    text = sp.statement()
    assert "حمولة المهمة فقط" in text
    assert "على جهاز صاحب الحساب" in text
    assert "مش بيقدر يقراها" in text


def test_the_allowed_server_fields_are_the_minimum():
    assert set(sp.SERVER_FIELDS) <= {"task_text", "params", "created_at", "status", "result_code"}
    for field_name in sp.SERVER_FIELDS:
        assert not any(bad in field_name for bad in sp.FORBIDDEN_KEYS)


def test_a_file_on_his_device_counts_as_a_device_task():
    assert sp.needs_device("اقرا الملف اللي على جهازي ولخّصه")
    assert sp.needs_device("دور في ملفاتي على اللابتوب")
    assert not sp.needs_device("قولي إيه الطقس في القاهرة")
