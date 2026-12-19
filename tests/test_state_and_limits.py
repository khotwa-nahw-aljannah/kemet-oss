"""الحالة بتفضل بعد القفل، النقل بيفرّق بين المزوّدين، والرد الطويل بيتقسّم."""
from __future__ import annotations

import io
import json

import pytest

from kemet_ext import channel, entry, identity, textsafe, transport_http, webhook_guard
from kemet_ext.providers import ProviderError
from kemet_ext.router import ProviderInfo

KEY = bytes(range(32))


# ------------------------------------------------------- px-1-7
def test_the_kill_switch_survives_a_restart(tmp_path):
    db = str(tmp_path / "guard.sqlite")
    first = webhook_guard.Guard(open_bot=True, path=db, key=KEY)
    first.kill()
    again = webhook_guard.Guard(open_bot=True, path=db, key=KEY)
    assert again.killed is True
    assert again.accept("u-1", "p").reason == "killed"


def test_a_seen_update_is_still_seen_after_a_restart(tmp_path):
    db = str(tmp_path / "guard.sqlite")
    first = webhook_guard.Guard(open_bot=True, path=db, key=KEY)
    assert first.accept("u-1", "p").allowed
    first.finish("u-1", ok=True)
    again = webhook_guard.Guard(open_bot=True, path=db, key=KEY)
    assert again.accept("u-1", "p").reason == "duplicate"


# بند المراجعة px-3-11 — الدليل على إنه مقفول
def test_the_daily_cap_survives_a_restart(tmp_path):
    db = str(tmp_path / "guard.sqlite")
    first = webhook_guard.Guard(open_bot=True, per_person_daily=1, path=db, key=KEY)
    assert first.accept("u-1", "p").allowed
    first.finish("u-1", ok=True)
    again = webhook_guard.Guard(open_bot=True, per_person_daily=1, path=db, key=KEY)
    assert again.accept("u-2", "p").reason == "person_limit"


def test_the_guard_state_file_has_no_plain_ids(tmp_path):
    db = tmp_path / "guard.sqlite"
    guard = webhook_guard.Guard(open_bot=True, path=db, key=KEY)
    guard.accept("update-secret-123", "p")
    assert b"update-secret-123" not in db.read_bytes()


def test_a_guard_without_a_path_stays_in_memory():
    guard = webhook_guard.Guard(open_bot=True)
    assert guard.path == "" and guard._db is None


# ------------------------------------------------------- px-1-8
def test_each_provider_gets_its_own_endpoint():
    seen = []

    def opener(request, timeout=None):
        seen.append((request.full_url, request.headers.get("Authorization")))
        return io.BytesIO(json.dumps({"response": "تمام"}).encode("utf-8"))

    transport = transport_http.make(
        opener=opener,
        providers={"alpha": {"url": "https://alpha.example/v1", "token": "t-alpha"},
                   "beta": {"url": "https://beta.example/v1", "token": "t-beta"}},
    )
    transport(ProviderInfo("alpha", ("chat",), True, "x"), "س")
    transport(ProviderInfo("beta", ("chat",), True, "x"), "س")
    assert seen[0][0] == "https://alpha.example/v1"
    assert seen[1][0] == "https://beta.example/v1"
    assert "t-alpha" in seen[0][1] and "t-beta" in seen[1][1]


def test_an_unconfigured_provider_is_a_known_failure():
    transport = transport_http.make(providers={})
    with pytest.raises(ProviderError):
        transport(ProviderInfo("gamma", ("chat",), True, "x"), "س")


# ------------------------------------------------------- px-1-9
def test_a_huge_message_is_refused_honestly():
    answer = entry.respond("ا" * (entry.MAX_INPUT_CHARS + 1), model=lambda p: "تمام")
    assert answer.source == "none"
    assert answer.text == entry.TOO_LONG


def test_a_long_answer_is_split_without_cutting_words():
    body = ("سطر قصير\n" * 900).strip()
    chunks = textsafe.split_long(body, limit=200)
    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert "".join(chunks) == body


def test_the_pipeline_carries_the_chunks():
    pipe = channel.Pipeline(guard=webhook_guard.Guard(open_bot=True),
                            identity=identity.IdentityMap())
    out = pipe.handle(channel.Inbound("telegram", "555555", "u-1", "احسب 12 + 30 * 2"))
    assert out.chunks and out.chunks[0] == out.text


def test_assemble_persists_the_guard_when_it_can(tmp_path):
    from kemet_ext import assemble

    db = str(tmp_path / "state.sqlite")
    env = {"KEMET_STATE_DB": db, "KEMET_DATA_KEY": "ab" * 32}
    rt = assemble.build(env, open_bot=True)
    rt.pipeline.guard.kill()
    again = assemble.build(env, open_bot=True)
    assert again.pipeline.guard.killed is True


def test_assemble_says_so_when_the_guard_state_cannot_be_saved(tmp_path):
    from kemet_ext import assemble

    rt = assemble.build({"KEMET_STATE_DB": str(tmp_path / "s.sqlite")}, open_bot=True)
    assert any("حراسة" in item for item in rt.missing)
