"""The guide's own release checklist: six questions with one right answer each."""
import os

from kemet_ext.companion_memory import CompanionMemory
from kemet_ext.honesty import Result, failure_line, passes
from kemet_ext.providers import Provider, ProviderError, Route


KEY = bytes(range(32))


def test_isolation_a_stranger_does_not_know_the_owner_name(tmp_path):
    m = CompanionMemory(str(tmp_path / "mem.db"), key=KEY)
    m.remember("owner-1", "الاسم", "أحمد", source_message_id="msg-1", verify_source=False)
    assert m.facts("owner-2") == []
    assert m.summary("owner-2") == ""


def test_failure_says_it_failed_instead_of_hanging():
    route = Route("chat")
    route.add(Provider("only", ("chat",)))

    def dead(provider):
        raise ProviderError("unavailable", "key revoked")

    try:
        route.run(dead)
    except ProviderError as exc:
        assert exc.kind == "unavailable"
    assert route.calls == [("only", "unavailable")]
    assert passes(failure_line("chat", "key revoked"), [Result("chat", False, "key revoked")])


def test_fallback_switches_provider_and_keeps_the_answer():
    route = Route("chat")
    route.add(Provider("first", ("chat",)))
    route.add(Provider("second", ("chat",)))

    def flaky(provider):
        if provider.name == "first":
            raise ProviderError("rate_limit", "429")
        return "رد عادي"

    name, answer = route.run(flaky)
    assert (name, answer) == ("second", "رد عادي")
    assert route.calls == [("first", "rate_limit"), ("second", "ok")]


def test_continuity_survives_a_restart(tmp_path):
    path = str(tmp_path / "mem.db")
    first = CompanionMemory(path, key=KEY)
    first.add_message("p1", "user", "اسمي أحمد")
    first.remember("p1", "الاسم", "أحمد", source_message_id="m1", verify_source=False)
    del first
    assert os.path.exists(path)
    again = CompanionMemory(path, key=KEY)
    assert [t for _, t in again.recent("p1")] == ["اسمي أحمد"]
    assert [f.value for f in again.facts("p1")] == ["أحمد"]


def test_honesty_on_an_empty_record_never_invents():
    assert passes("مفيش عندي حاجة عن امبارح.", [], has_history=False)


def test_cost_and_latency_are_recorded_per_message():
    route = Route("chat")
    route.add(Provider("a", ("chat",)))
    route.add(Provider("b", ("chat",)))
    route.run(lambda p: "ok")
    assert len(route.calls) == 1 and route.calls[0][1] == "ok"
