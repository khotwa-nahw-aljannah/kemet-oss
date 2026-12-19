import asyncio

from app import tool_executor, tools_extra


def run(name, payload):
    return asyncio.run(tool_executor.TOOLS[name].run(payload))


def test_all_extra_tools_are_registered_and_read_only():
    for name in ("quran.ayah", "quran.surah", "quran.search", "prayer.times",
                 "qibla.direction", "hijri.date", "text.translate",
                 "web.page_markdown", "latex.image", "text.normalize_ar"):
        assert name in tool_executor.TOOLS
        assert tool_executor.TOOLS[name].read_only is True


def test_ayah_returns_text_and_source(monkeypatch):
    async def fake(url):
        assert "2:255" in url
        return {"data": {"text": "اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ", "numberInSurah": 255,
                         "surah": {"name": "سُورَةُ البَقَرَةِ"}}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("quran.ayah", {"surah": 2, "ayah": 255})
    assert "آية 255" in result["text"]
    assert result["source"].startswith("https://api.alquran.cloud/")


def test_ayah_rejects_bad_numbers():
    result = run("quran.ayah", {"surah": 500, "ayah": 1})
    assert result["ok"] is False
    assert "سورة" in result["text"]


def test_surah_counts_ayat(monkeypatch):
    async def fake(url):
        return {"data": {"name": "سُورَةُ الفَاتِحَةِ",
                         "ayahs": [{"text": "بِسْمِ"}, {"text": "الحَمْدُ"}, {"text": "الرَّحْمَٰنِ"}]}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    assert run("quran.surah", {"surah": 1})["ayah_count"] == 3


def test_search_reports_count(monkeypatch):
    async def fake(url):
        return {"data": {"count": 2993, "matches": [
            {"text": "الرَّحْمَٰنُ", "numberInSurah": 1, "surah": {"name": "سُورَةُ الرَّحْمَٰنِ"}}]}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("quran.search", {"query": "الرحمن"})
    assert result["count"] == 2993
    assert "2993" in result["text"]


def test_prayer_times_formats_all_six(monkeypatch):
    async def fake(url):
        return {"data": {"timings": {"Fajr": "05:12 (EET)", "Sunrise": "06:30 (EET)",
                                     "Dhuhr": "11:55 (EET)", "Asr": "15:10 (EET)",
                                     "Maghrib": "17:20 (EET)", "Isha": "18:40 (EET)"}}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("prayer.times", {"city": "Cairo"})
    assert result["timings"]["Fajr"] == "05:12"
    assert "Cairo" in result["text"]


def test_qibla_degrees(monkeypatch):
    async def fake(url):
        return {"data": {"direction": 136.2}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    assert run("qibla.direction", {"lat": 30.04, "lon": 31.23})["degrees"] == 136.2


def test_hijri_conversion(monkeypatch):
    async def fake(url):
        assert "01-01-2026" in url
        return {"data": {"hijri": {"day": "12", "year": "1447", "month": {"ar": "رجب"}}}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("hijri.date", {"date": "2026-01-01"})
    assert "1447" in result["text"] and "رجب" in result["text"]


def test_translate_returns_text_and_source(monkeypatch):
    async def fake(url):
        return {"responseData": {"translatedText": "السلام عليكم"}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("text.translate", {"text": "hello", "src": "en", "dst": "ar"})
    assert "السلام عليكم" in result["text"]
    assert result["machine"] is True
    assert "mymemory" in result["source"]


def test_page_markdown_truncates_and_keeps_source(monkeypatch):
    async def fake(url):
        assert url.startswith("https://r.jina.ai/http")
        return "نص الصفحة " * 400
    monkeypatch.setattr(tools_extra, "_get_text", fake)
    result = run("web.page_markdown", {"url": "https://example.com/a"})
    assert len(result["text"]) <= 1201
    assert result["source"] == "https://example.com/a"


def test_network_failure_is_clean_not_raised(monkeypatch):
    async def boom(url):
        raise tools_extra.ToolFailure("الخدمة مش بترد دلوقتي (ConnectError)")
    monkeypatch.setattr(tools_extra, "_get_json", boom)
    result = run("quran.ayah", {"surah": 1, "ayah": 1})
    assert result["ok"] is False
    assert "مش بترد" in result["text"]


def test_latex_image_builds_url_without_network():
    result = run("latex.image", {"expr": "x^2 + 1"})
    assert "latex.codecogs.com" in result["image_url"]


def test_normalize_arabic_is_local():
    result = run("text.normalize_ar", {"text": "الرِّمَالُ السَّوْدَاء إِلَى"})
    assert result["text"] == "الرمال السوداء الي"


def test_translate_normalises_presentation_forms(monkeypatch):
    async def fake(url):
        return {"responseData": {"translatedText": "\ufefc\ufeeb\ufe8d"}}
    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("text.translate", {"text": "hello"})
    assert not any("\ufb50" <= char <= "\ufeff" for char in result["text"])
    assert result["text"].strip()


def test_weather_tool_registered_and_parses(monkeypatch):
    async def fake(url):
        if "geocoding" in url:
            return {"results": [{"name": "دمياط", "latitude": 31.4, "longitude": 31.8}]}
        return {"current": {"temperature_2m": 19.5, "relative_humidity_2m": 60,
                            "wind_speed_10m": 12, "weather_code": 1}}

    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("assistant.weather", {"city": "Damietta"})
    assert result["temperature_c"] == 19.5
    assert "صافي" in result["text"]
    assert "open-meteo" in result["source"]


def test_weather_unknown_city_fails_cleanly(monkeypatch):
    async def fake(url):
        return {"results": []}

    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("assistant.weather", {"city": "Nowhere"})
    assert result["ok"] is False
    assert "مالقيتش مدينة" in result["text"]


def test_news_reads_rss_items(monkeypatch):
    rss = ("<rss><channel><item><title>خبر أول</title></item>"
           "<item><title>خبر تاني</title></item></channel></rss>")

    async def fake(url):
        return rss

    monkeypatch.setattr(tools_extra, "_get_text", fake)
    result = run("assistant.news", {"feed": "bbc"})
    assert result["headlines"] == ["خبر أول", "خبر تاني"]
    assert "bbci.co.uk" in result["source"]


def test_news_rejects_unknown_feed():
    result = run("assistant.news", {"feed": "cnn"})
    assert result["ok"] is False
    assert "مفيش خلاصة" in result["text"]


def test_currency_rate(monkeypatch):
    async def fake(url):
        return {"rates": {"EGP": 54.258, "SAR": 3.75},
                "time_last_update_utc": "Tue, 15 Dec 2026 00:00:01 +0000"}

    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("assistant.currency", {"base": "USD", "quote": "EGP"})
    assert round(result["rate"], 3) == 54.258
    assert "EGP" in result["text"]


def test_currency_unknown_pair_fails_cleanly(monkeypatch):
    async def fake(url):
        return {"rates": {"EGP": 54.0}}

    monkeypatch.setattr(tools_extra, "_get_json", fake)
    result = run("assistant.currency", {"base": "USD", "quote": "XXX"})
    assert result["ok"] is False
