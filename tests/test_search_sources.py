"""سجل مصادر البحث: عشرة مصادر، وتقييم صحة بين التشغيلات."""
import json

import pytest

from app import search_sources as ss


def test_there_are_ten_sources():
    assert len(ss.SOURCES) == 10
    assert len({source.name for source in ss.SOURCES}) == 10


def test_the_proven_engine_is_first_by_default():
    health = {source.name: ss._blank() for source in ss.SOURCES}
    assert ss.ordered(health)[0].name == "duckduckgo-lite"


def test_a_source_that_fails_three_times_drops_to_the_end():
    health = {source.name: ss._blank() for source in ss.SOURCES}
    health["duckduckgo-lite"]["fail"] = 3
    health["duckduckgo-lite"]["consecutive_fails"] = 3
    health["news"]["ok"] = 5
    order = [source.name for source in ss.ordered(health)]
    assert order[0] == "news"
    assert order[-1] == "duckduckgo-lite"


def test_a_success_brings_a_source_back():
    health = {source.name: ss._blank() for source in ss.SOURCES}
    health["brave"]["consecutive_fails"] = 3
    health["brave"]["ok"] = 9
    health["brave"]["fail"] = 3
    health["duckduckgo-lite"]["ok"] = 1
    order = [source.name for source in ss.ordered(health)]
    assert order.index("duckduckgo-lite") < order.index("brave")


def test_health_is_written_to_disk_and_read_back(tmp_path, monkeypatch):
    path = tmp_path / "health.json"
    monkeypatch.setattr(ss, "HEALTH_PATH", str(path))
    ss.record("news", True, 200)
    ss.record("news", False, 202)
    ss.record("news", False, 429)
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["news"]["ok"] == 1
    assert stored["news"]["fail"] == 2
    assert stored["news"]["consecutive_fails"] == 2
    assert stored["news"]["last_block_at"]      # 429 بيسجّل وقت البلوك
    loaded = ss.load_health()
    assert loaded["news"]["ok"] == 1
    assert set(loaded) == {source.name for source in ss.SOURCES}


def test_table_reports_a_success_rate_for_every_source():
    rows = ss.table({source.name: ss._blank() for source in ss.SOURCES})
    assert len(rows) == 10
    assert all("success_rate" in row and "rank" in row for row in rows)


@pytest.mark.parametrize("markup,expected", [
    ('<a href="https://x.example/one">عنوان نتيجة حقيقية</a>', 1),
    ('<a href="https://duckduckgo.com/y">DuckDuckGo settings</a>', 0),
    ('<a href="https://x.example/a">قصير</a>', 0),
])
def test_generic_anchor_parser_skips_junk(markup, expected):
    assert len(ss._anchors(markup, ("duckduckgo.com",), 5)) == expected


def test_rss_parser_reads_titles_and_links():
    markup = ("<item><title>خبر أول</title><link>https://x.example/1</link></item>"
              "<item><title>خبر تاني</title><link>https://x.example/2</link></item>")
    rows = ss._rss(markup, (), 5)
    assert [row["title"] for row in rows] == ["خبر أول", "خبر تاني"]
    assert rows[1]["url"] == "https://x.example/2"
