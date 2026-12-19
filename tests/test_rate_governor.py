"""حاكم المعدّل: بكتين لكل (مزوّد، موديل)، وتزامن محدود، وحجز مقدّم للتوكنز."""

from types import SimpleNamespace

from app import rate_governor


def _governor():
    return rate_governor.Governor()


def test_the_declared_profile_comes_from_the_limits_file():
    profile = _governor().profile("groq", "openai/gpt-oss-120b")

    assert profile["rpm"] == 10
    assert profile["tpm"] == 8000
    assert profile["state"] == "declared"


def test_an_unpublished_provider_gets_the_conservative_profile():
    """pollinations مابينشرش سقف؛ gemini بقى معلن (٥٠٠) فمش مثال صالح."""
    profile = _governor().profile("pollinations", "openai-fast")

    assert profile["rpm"] == rate_governor.CONSERVATIVE["rpm"]
    assert profile["concurrency"] == 1
    assert profile["state"] == "unpublished"


def test_the_request_bucket_empties_after_the_per_minute_limit():
    governor = _governor()
    granted = [governor.try_acquire("groq", "openai/gpt-oss-120b", 10).granted for _ in range(10)]

    assert granted == [True] * 10
    assert governor.try_acquire("groq", "openai/gpt-oss-120b", 10).granted is False


def test_the_bucket_refills_after_a_minute():
    governor = _governor()
    for _ in range(10):
        governor.try_acquire("groq", "openai/gpt-oss-120b", 10, now=1000.0)

    assert governor.try_acquire("groq", "openai/gpt-oss-120b", 10, now=1061.0).granted is True


def test_a_short_reply_refunds_the_unused_token_reservation():
    governor = _governor()
    ticket = governor.try_acquire("groq", "openai/gpt-oss-120b", 100, max_output=500)
    tokens = governor._tokens[("groq", "openai/gpt-oss-120b")]
    after_reserve = tokens.tokens

    governor.settle(ticket, 50)

    assert tokens.tokens > after_reserve
    assert tokens.tokens == 8000 - 100 - 50


def test_a_rejected_ticket_costs_nothing():
    governor = _governor()
    governor.try_acquire("groq", "openai/gpt-oss-120b", 9000, max_output=0)

    tokens = governor._tokens[("groq", "openai/gpt-oss-120b")]
    assert tokens.tokens == 8000


def test_each_provider_and_model_has_its_own_buckets():
    governor = _governor()
    governor.try_acquire("groq", "openai/gpt-oss-120b", 9000, max_output=0)

    assert governor.try_acquire("groq", "whisper-large-v3", 10).granted is True


def test_the_cap_is_the_lower_of_declared_and_the_operating_ceiling():
    from app import provider_quota

    entry = SimpleNamespace(key="groq", model="openai/gpt-oss-120b")

    assert provider_quota.cap_for(entry, ceiling=50) == (50, "ceiling")
    assert provider_quota.cap_for(entry, ceiling=500) == (100, "declared")


def test_an_unpublished_provider_is_capped_by_the_conservative_profile():
    from app import provider_quota

    entry = SimpleNamespace(key="pollinations", model="openai-fast")

    cap, source = provider_quota.cap_for(entry, ceiling=500)
    assert cap == rate_governor.CONSERVATIVE["rpd"]
    assert source == "conservative"


def test_the_operating_ceiling_also_caps_the_conservative_profile():
    from app import provider_quota

    entry = SimpleNamespace(key="pollinations", model="openai-fast")

    assert provider_quota.cap_for(entry, ceiling=50) == (50, "ceiling")


def test_horde_cap_is_labelled_as_our_local_guard_not_a_provider_limit():
    """horde مابينشرش سقف يومي: ١٥٠ حارس محلي، والملف لازم يقول كده."""
    from app import provider_quota

    entry = SimpleNamespace(key="horde", model="koboldcpp/Apertus-v1.5-8B")

    assert provider_quota.cap_for(entry) == (150, "operational-guard")


def test_prompt_tokens_estimates_the_whole_conversation():
    messages = [{"role": "system", "text": "ا" * 300}, {"role": "user", "text": "ب" * 300}]

    assert rate_governor.prompt_tokens(messages) == 200
