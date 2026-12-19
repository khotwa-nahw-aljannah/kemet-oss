"""الأوفلاين: كاش بأعمار، وضع خفيف، ومؤشر انتظار."""
from __future__ import annotations

from kemet_ext import offline as of


def test_a_fresh_entry_is_served():
    cache = of.Cache()
    cache.put("إعراب المبتدأ", "مرفوع", "lesson")
    assert cache.get("إعراب المبتدأ") == "مرفوع"


def test_an_expired_entry_is_not_served():
    cache = of.Cache()
    entry = cache.put("سعر", "١٠٠", "price")
    assert cache.get("سعر", now=entry.stored_at + of.TTL_SECONDS["price"] + 1) is None


def test_ttl_differs_by_kind():
    assert of.TTL_SECONDS["curriculum"] > of.TTL_SECONDS["price"]


def test_stale_entries_are_listed():
    cache = of.Cache()
    entry = cache.put("خبر", "نص", "news")
    assert cache.stale(now=entry.stored_at + 3600)


def test_offline_answers_from_cache_and_says_so():
    cache = of.Cache()
    cache.put("سؤال", "إجابة محفوظة", "lesson")
    out = of.answer_offline("سؤال", cache)
    assert out["answered"] is True and out["from_cache"] is True
    assert "محفوظة" in out["note"]


def test_offline_without_a_cached_answer_is_honest():
    out = of.answer_offline("سؤال جديد", of.Cache())
    assert out["answered"] is False
    assert "مفيش" in out["note"]


def test_the_weak_network_profile_blocks_autoplay():
    profile = of.Profile.weak_network()
    assert of.should_download(profile, 50) is False


def test_a_normal_profile_allows_media():
    assert of.should_download(of.Profile("normal"), 50) is True


def test_the_media_cap_is_respected():
    profile = of.Profile("weak", autoplay_media=True, max_media_kb=100)
    assert of.should_download(profile, 500) is False
    assert of.should_download(profile, 50) is True


def test_the_wait_indicator_reports_the_first_byte():
    watch = of.Stopwatch()
    watch.mark_first()
    assert "بدأت أرد" in watch.line()
    watch.finish()
    assert "خلصت" in watch.line()


def test_a_dropped_connection_mid_way_is_simulated():
    net = of.FakeNetwork(drop_after=1)
    assert net.call(lambda: "ok") == "ok"
    try:
        net.call(lambda: "ok")
    except ConnectionError as exc:
        assert "قطعت" in str(exc)
    else:
        raise AssertionError("لازم يقطع")


def test_the_limits_are_written():
    assert "الكاش" in of.limits()["cache"]
