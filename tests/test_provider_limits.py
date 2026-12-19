"""حدود المزوّدين من الملف: مصدر وتاريخ وحالة، وممنوع تخمين رقم مش معلن."""

from app import provider_limits


def test_groq_declared_numbers_are_read_from_the_file():
    assert provider_limits.rpd("groq", "openai/gpt-oss-120b") == 100
    assert provider_limits.rpm("groq", "openai/gpt-oss-120b") == 10


def test_an_unpublished_gemini_limit_stays_unknown():
    entry = provider_limits.limit_for("gemini", "gemini-3.5-flash-lite")

    assert entry["rpd"] is None
    assert entry["state"] == "unpublished"


def test_an_unknown_model_is_reported_as_unknown_not_zero():
    entry = provider_limits.limit_for("nobody", "nothing")

    assert entry["rpd"] is None
    assert entry["state"] == "unknown"


def test_every_declared_number_has_a_source_and_a_date():
    summary = provider_limits.summarise()

    assert summary["verified_on"]
    for row in summary["rows"]:
        assert row["source"].startswith("http"), row["model"]
        assert row["verified_on"], row["model"]
        if row["rpd"] is not None:
            assert row["state"] == "declared", row["model"]


def test_automatic_adjustment_only_goes_down():
    assert provider_limits.decrease_only(100, 50) == 40
    assert provider_limits.decrease_only(100, 200) == 100
    assert provider_limits.decrease_only(10, 50) == 10


def test_automatic_adjustment_never_goes_below_the_floor():
    assert provider_limits.decrease_only(100, 1) == provider_limits.FLOOR


def test_a_missing_observation_changes_nothing():
    assert provider_limits.decrease_only(100, None) == 100
    assert provider_limits.decrease_only(None, 0) is None


def test_an_unpublished_limit_gets_a_working_cap_from_observation():
    assert provider_limits.decrease_only(None, 10) == 8
