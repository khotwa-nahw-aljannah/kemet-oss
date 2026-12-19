"""The router keeps the order, switches when it should, and remembers who failed."""
import pytest

from kemet_ext.providers import ProviderError
from kemet_ext.router import CATALOG, Router


def test_the_catalog_is_free_only_and_says_where_it_read_that():
    for info in CATALOG:
        assert info.free_tier is True
        assert info.source_url.startswith("https://")


def test_every_capability_has_at_least_two_verified_free_providers():
    for capability in ("chat", "code"):
        assert len(Router().providers_for(capability)) >= 2


def test_an_unverified_provider_is_not_in_the_router():
    from kemet_ext.router import PENDING

    names = {info.name for info in CATALOG}
    assert not (names & {name for name, _ in PENDING})


def test_the_first_provider_that_works_answers():
    router = Router()
    name, result = router.call("chat", lambda info: f"رد من {info.name}")
    assert result.startswith("رد من") and name


def test_a_rate_limit_switches_to_the_next_provider():
    router = Router()

    def flaky(info):
        if info.name == router.providers_for("chat")[0].name:
            raise ProviderError("rate_limit", "429")
        return "رد"

    name, result = router.call("chat", flaky)
    assert result == "رد" and name != router.providers_for("chat")[0].name
    stats = {row["provider"]: row for row in router.stats()}
    assert stats[router.providers_for("chat")[0].name]["fail"] == 1


def test_a_bad_request_from_one_provider_does_not_stop_the_chain():
    router = Router()
    seen = []

    def work(info):
        seen.append(info.name)
        if len(seen) == 1:
            raise ProviderError("bad_request", "400")
        return "من التاني"

    name, text = router.call("chat", work)
    assert text == "من التاني" and len(seen) == 2


def test_every_provider_refusing_the_shape_is_one_clear_error():
    router = Router()

    def broken(info):
        raise ProviderError("bad_request", "400")

    with pytest.raises(ProviderError) as err:
        router.call("chat", broken)
    assert err.value.kind == "bad_request"


def test_every_provider_failing_raises_the_last_failure():
    router = Router()

    def dead(info):
        raise ProviderError("timeout", "t")

    with pytest.raises(ProviderError):
        router.call("chat", dead)
    assert all(row["ok"] == 0 for row in router.stats())


def test_a_daily_cap_is_respected():
    from kemet_ext.router import ProviderInfo

    router = Router((ProviderInfo("only", ("chat",), True, "https://x", daily_limit=1),))
    router.call("chat", lambda info: "ok")
    with pytest.raises(ProviderError):
        router.call("chat", lambda info: "ok")


def test_the_stats_rank_the_provider_that_answers_more_first():
    router = Router()
    router.call("chat", lambda info: "ok")
    rows = router.stats()
    assert rows[0]["share"] == 1.0


def test_an_open_arabic_model_is_not_claimed_as_available():
    from kemet_ext import router as r

    chain = r.arabic_chain()
    assert "jais" not in chain
    assert chain[0] in ("gemini", "openrouter-free")


def test_a_hosted_arabic_model_goes_first():
    from kemet_ext import router as r

    chain = r.arabic_chain(hosted=("jais",))
    assert chain[0] == "jais"


def test_the_arabic_chain_always_has_a_free_fallback():
    from kemet_ext import router as r

    chain = r.arabic_chain()
    assert len(chain) >= 2
    assert "openrouter-free" in chain


def test_every_arabic_model_carries_a_note():
    from kemet_ext import router as r

    notes = r.arabic_notes()
    assert set(notes) == {"jais", "gemini", "openrouter-free", "mistral-free"}
    assert all(notes.values())
