"""Batch 1, part four: the mechanisms that needed a decision, not a guard.

Contradiction resolution, citation validation, page heading context, the
source-diversity score and quota reconciliation. Each fails on the build
before this part, which is why it is here.
"""

from __future__ import annotations

from app import quota, web_search
from app.brain import memory_rules, sourcing


# 1. An explicit correction outranks the older statement it corrects.
def test_a_correction_supersedes_the_statement_it_corrects():
    memories = [
        {"content": "لأ، الصح إن معاده يوم الخميس مش الأربع", "created_at": 3},
        {"content": "معاده يوم الأربع الساعة 6", "created_at": 2},
        {"content": "بيحب القهوة السادة", "created_at": 1},
    ]

    kept = memory_rules.reconcile(memories)

    contents = [item["content"] for item in kept]
    assert contents[0].startswith("لأ")
    assert "معاده يوم الأربع الساعة 6" not in contents
    assert "بيحب القهوة السادة" in contents


def test_without_a_correction_nothing_is_dropped():
    memories = [
        {"content": "معاده يوم الأربع الساعة 6", "created_at": 2},
        {"content": "بيحب القهوة السادة", "created_at": 1},
    ]
    assert len(memory_rules.reconcile(memories)) == 2


# 2. A search snippet is never labelled as a page that was read.
def test_a_snippet_is_labelled_as_a_search_result_not_a_source_page():
    snippet = sourcing.AnswerSource(
        sentence="باقة 40 جيجا بـ 200 جنيه",
        url="https://example.com/plans",
        domain="example.com",
        origin="snippet",
    )
    page = sourcing.AnswerSource(
        sentence="باقة 40 جيجا بـ 200 جنيه",
        url="https://example.com/plans",
        domain="example.com",
        origin="page",
    )

    assert sourcing.citation_label(snippet) == "نتيجة بحث"
    assert sourcing.citation_label(page) == "صفحة مقروءة"


# 3. A sentence keeps the heading it sat under on the page.
def test_a_page_sentence_carries_the_heading_it_sat_under():
    html = (
        "<html><body><h2>باقات الإنترنت</h2>"
        "<p>باقة 40 جيجا بـ 200 جنيه شهريا</p>"
        "<h2>باقات الموبايل</h2><p>باقة 10 جيجا بـ 90 جنيه</p></body></html>"
    )

    found = web_search.sentences_with_headings(html)

    assert found[0]["text"].strip().startswith("باقة 40 جيجا")
    assert "باقات الإنترنت" in found[0]["heading"]


# 5. Estimated use is checked against what the provider reported.
def test_quota_reconciliation_reports_the_drift():
    quota.reset_reconciliation()

    same = quota.reconcile("groq", estimated=100, reported=100)
    assert same["drift"] == 0.0

    off = quota.reconcile("groq", estimated=100, reported=160)
    assert off["drift"] > 0.2
    assert quota.reported("groq") == 160


# 4. The wiring: a corrected memory never reaches the model, and a page read
#    keeps the heading its sentence sat under.
def test_the_answering_path_reconciles_memory_before_the_model():
    import inspect

    from app.brain.drafting import BrainService

    source = inspect.getsource(BrainService._ask)
    assert "memory_rules.reconcile" in source


def test_a_page_read_passes_the_heading_into_the_candidate(monkeypatch):
    import asyncio

    async def fake_page(url, *, client=None, limit=6):
        return [{"text": "باقة 40 جيجا بـ 200 جنيه", "heading": "باقات الإنترنت"}]

    monkeypatch.setattr(web_search, "read_page_sentences", fake_page)

    found = asyncio.run(
        web_search.read_pages(
            [
                {
                    "title": "WE plans",
                    "snippet": "",
                    "url": "https://example.com/plans",
                }
            ]
        )
    )

    assert found
    assert found[0]["context"] == "باقات الإنترنت"
    assert found[0]["text"].startswith("باقة 40 جيجا")
