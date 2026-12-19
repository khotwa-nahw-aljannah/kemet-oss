"""The companion layer inside KEMET: off means nothing changed."""
import asyncio
import hashlib

import pytest

from app import companion
from app.brain import prompts
from app.companion import State


class DeadSession:
    async def execute(self, *a, **kw):
        raise RuntimeError("db is down")

    async def commit(self):
        raise RuntimeError("db is down")

    async def rollback(self):
        raise RuntimeError("db is down")


def test_the_prompt_is_byte_identical_with_no_state():
    assert prompts.build_system_content() == prompts.build_system_content(state_block="")


def test_a_state_block_is_added_last():
    plain = prompts.build_system_content(owner_name="أحمد")
    with_state = prompts.build_system_content(owner_name="أحمد", state_block="مزاجه واطي")
    assert with_state.startswith(plain)
    assert with_state.rstrip().endswith("مزاجه واطي")


def test_an_empty_state_block_adds_nothing():
    assert prompts.build_system_content(state_block="   ") == prompts.build_system_content()


def test_the_switch_is_off_by_default(monkeypatch):
    monkeypatch.delenv(companion.ENV_SWITCH, raising=False)
    assert companion.enabled() is False


def test_off_returns_the_same_reply_object(monkeypatch):
    monkeypatch.delenv(companion.ENV_SWITCH, raising=False)
    text = "**مهم** الرد"
    assert companion.apply(text) is text


def test_on_strips_only_the_marks(monkeypatch):
    monkeypatch.setenv(companion.ENV_SWITCH, "on")
    assert companion.apply("**مهم**: راجع `السبت`") == "مهم: راجع السبت"


def test_off_keeps_the_exact_key_the_app_makes_today(monkeypatch):
    from app import student_memory

    monkeypatch.delenv(companion.ENV_SWITCH, raising=False)
    monkeypatch.setenv("KEMET_STUDENT_KEY_SALT", "s3cret")
    assert companion.person_key_for("whatsapp", "201000000000") == student_memory.student_key(
        "whatsapp", "201000000000"
    )


def test_on_refuses_a_username_as_a_key(monkeypatch):
    monkeypatch.setenv(companion.ENV_SWITCH, "on")
    with pytest.raises(Exception):
        companion.person_key_for("telegram", "@ahmed")


def test_the_state_block_is_empty_when_the_switch_is_off(monkeypatch):
    monkeypatch.delenv(companion.ENV_SWITCH, raising=False)
    assert asyncio.run(companion.state_block(DeadSession(), person_key="p1")) == ""


def test_the_state_paths_fail_open(monkeypatch):
    monkeypatch.setenv(companion.ENV_SWITCH, "on")
    assert asyncio.run(companion.state_block(DeadSession(), person_key="p1")) == ""
    assert asyncio.run(companion.load(DeadSession(), "p1")) == State()
    asyncio.run(companion.observe(
        DeadSession(), person_key="p1",
        owner_id="00000000-0000-0000-0000-000000000000",
        user_text="أنا تعبان", source_message_id="m1",
    ))


def test_a_plain_question_moves_nothing():
    assert companion.detect_kind("إزاي أذاكر الفيزياء؟") is None


def test_the_moments_are_read():
    assert companion.detect_kind("آسف يا أحمد") == "اعتذار"
    assert companion.detect_kind("الكلام ده غبي") == "خناق"
    assert companion.detect_kind("أنا تعبان ومش عارف أعمل ايه") == "سؤال شخصي"


def test_the_state_line_stays_quiet_until_it_matters():
    assert companion.block(State()) == ""
    assert "مزاني" not in companion.block(State(valence=0.2))
    assert "مزاجه واطي" in companion.block(State(valence=0.2))
