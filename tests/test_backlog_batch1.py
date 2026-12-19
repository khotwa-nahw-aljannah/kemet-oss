"""Batch 1 of the harvest: mechanisms that were not in the tree yet.

Each test names the mechanism it holds. They fail on the build before the
batch, which is the point: a mechanism that cannot fail first is a
preference, not a fix.
"""

from __future__ import annotations

from app import net_guard, quota, web_search
from app.brain import prompts, sourcing


def _candidate(text, url="https://example.com/pricing", context=""):
    return {"text": text, "url": url, "context": context, "origin": "snippet"}


# 1. A paywalled page is never evidence, whatever its snippet says.
def test_a_paywalled_page_is_not_evidence():
    assert (
        sourcing.sources_that_answer(
            "بكام باقة 40 جيجا؟",
            [_candidate("باقة 40 جيجا بـ 200 جنيه. subscribe to continue reading")],
        )
        == []
    )


def test_a_paywalled_host_is_not_evidence_even_without_the_words():
    assert (
        sourcing.sources_that_answer(
            "بكام باقة 40 جيجا؟",
            [
                _candidate(
                    "باقة 40 جيجا بـ 200 جنيه",
                    url="https://www.nytimes.com/tech/plans",
                )
            ],
        )
        == []
    )


def test_an_ordinary_page_is_still_evidence():
    found = sourcing.sources_that_answer(
        "بكام باقة 40 جيجا؟",
        [_candidate("باقة 40 جيجا بـ 200 جنيه شهريا")],
    )
    assert found, "an ordinary sentence with the right product and figure"


# 2. Remembered statements are his words, not verified facts.
def test_the_prompt_says_memory_is_his_words_not_verified_facts():
    content = prompts.build_system_content(
        owner_name="أحمد",
        memories=[{"content": "بيحب القهوة السادة"}],
    )
    assert "كلامه" in content


# 3. A cited link has to be a public http(s) address.
def test_the_source_line_refuses_an_internal_link():
    assert (
        web_search.source_line(
            [{"title": "x", "snippet": "y", "url": "http://169.254.169.254/"}]
        )
        == ""
    )
    assert (
        web_search.source_line(
            [{"title": "x", "snippet": "y", "url": "https://example.com/p"}]
        )
        == "المصدر: https://example.com/p"
    )


# 4. The free-tier registry, and a warning before a limit is hit.
def test_the_quota_registry_names_the_providers_the_app_uses():
    for provider in ("groq", "pollinations", "telegram", "whatsapp"):
        assert provider in quota.LIMITS
        assert quota.LIMITS[provider]["limit"] > 0
        assert quota.LIMITS[provider]["source"]


def test_a_near_limit_warning_fires_once_per_provider():
    quota.reset_warnings()
    assert quota.near_limit("groq", 10) is False
    assert quota.near_limit("groq", 12000) is True
    assert quota.near_limit("groq", 13000) is False  # already warned


# 5. Every stored memory carries where it came from.
async def test_a_memory_row_keeps_the_message_and_turn_it_came_from(
    db_session_factory,
):
    import uuid as _uuid

    from sqlalchemy import text as _text

    from app.brain.drafting import BrainService
    from tests.test_unified_channels import brain_settings, seed_person

    class _Client:
        async def complete(self, messages):
            return "تمام يا أحمد."

    owner = _uuid.uuid4()
    async with db_session_factory() as session:
        channels = await seed_person(session, owner)
        service = BrainService(
            session, settings=brain_settings(), client=_Client()
        )
        await service.draft_for_inbound(
            account={
                "id": channels["telegram"]["account_id"],
                "owner_id": owner,
            },
            recipient_id=channels["telegram"]["recipient_id"],
            inbound_text="فكرني إني عايز أذاكر بكرة الصبح",
            provider_message_id="tg:provenance-1",
            provider="telegram",
        )

        row = (
            await session.execute(
                _text(
                    """
                    SELECT metadata FROM public.kemet_memory_items
                    WHERE owner_id = :owner
                    ORDER BY created_at DESC LIMIT 1
                    """
                ),
                {"owner": owner},
            )
        ).scalar_one()
        turn_id = (
            await session.execute(
                _text("SELECT id FROM public.kemet_turns WHERE owner_id = :owner"),
                {"owner": owner},
            )
        ).scalar_one()

    assert row["source_message_id"] == "tg:provenance-1"
    assert str(row["turn_id"]) == str(turn_id)


# 6. Every memory write on the inbound path keeps its message id.
def test_every_inbound_memory_write_passes_the_message_id():
    import inspect
    import re

    from app.brain.drafting import BrainService

    source = inspect.getsource(BrainService.draft_for_inbound)
    calls = re.findall(r"_remember_turn\((.*?)\)", source, flags=re.S)
    assert calls, "the inbound path writes memory"
    missing = [call for call in calls if "message_id=" not in call]
    assert not missing, f"memory written without its message id: {missing}"
