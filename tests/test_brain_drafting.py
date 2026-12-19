"""Drafting and memory, end to end against the disposable database.

The model is scripted, so these tests are deterministic and never touch the
network. They assert the two rules that matter: a draft lands in the outbox
and waits for approval, and what was said is written to memory and read back
into the next draft's context.
"""

import logging
import uuid
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import text

from app.brain.client import BrainError
from app import rate_limit
from app.brain.drafting import BrainService, RATE_LIMIT_NOTICE
from app.memory_repository import MemoryRepository

from tests.test_integration_outbox_flow import seed_connector



@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


class ScriptedClient:
    """Returns queued answers and records every request it was given."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    async def complete(self, messages):
        self.calls.append(list(messages))
        if not self.answers:
            raise AssertionError("The model was called more times than expected.")
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def brain_settings(**overrides):
    values = {
        "llm_base_url": "https://api.groq.com/openai/v1",
        "llm_model": "test-model",
        "llm_api_key": "test-key",
        "llm_timeout_seconds": 5.0,
        "llm_max_tokens": 200,
        "llm_temperature": 0.2,
        "llm_extract_memory": False,
        "brain_history_turns": 8,
        "brain_memory_items": 8,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def account_for(identities):
    return {"id": identities["account_id"], "owner_id": identities["owner_id"]}


async def count_rows(session, table, where, params):
    result = await session.execute(
        text(f"SELECT COUNT(*) FROM public.{table} WHERE {where}"),
        params,
    )
    return result.scalar_one()


@pytest.fixture
def identities():
    return {
        "owner_id": uuid.uuid4(),
        "account_id": uuid.uuid4(),
        "recipient_id": uuid.uuid4(),
        "outbox_id": uuid.uuid4(),
    }


async def test_inbound_message_becomes_a_draft_and_a_memory_row(
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    client = ScriptedClient("أهلاً يا أحمد، هبعتلك التفاصيل حالاً.")
    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=client,
    )

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="عايز أعرف مواعيد المذاكرة بكرة",
        provider_message_id="wamid.TEST1",
    )

    assert result["status"] == "drafted"
    assert result["reply"] == "أهلاً يا أحمد، هبعتلك التفاصيل حالاً."

    draft = (
        await db_session.execute(
            text(
                """
                SELECT status, delivery_outcome, message_kind,
                       payload ->> 'text' AS text, idempotency_key
                FROM public.kemet_connector_outbox
                WHERE owner_id = :owner_id
                """
            ),
            {"owner_id": identities["owner_id"]},
        )
    ).mappings().one()

    assert draft["status"] == "draft"
    assert draft["delivery_outcome"] == "pending"
    assert draft["message_kind"] == "text"
    assert draft["text"] == result["reply"]
    assert draft["idempotency_key"] == "brain:whatsapp:wamid.TEST1"

    memories = await MemoryRepository(db_session).search(
        owner_id=identities["owner_id"],
        query="مواعيد المذاكرة",
    )
    assert len(memories) == 1
    assert memories[0]["memory_type"] == "conversation"
    assert "مواعيد المذاكرة" in memories[0]["content"]


async def test_a_redelivered_message_never_creates_a_second_draft(
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    first = await BrainService(
        db_session,
        settings=brain_settings(),
        client=ScriptedClient("رد أول"),
    ).draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="رسالة واحدة بس",
        provider_message_id="wamid.SAME",
    )
    assert first["status"] == "drafted"

    second = await BrainService(
        db_session,
        settings=brain_settings(),
        client=ScriptedClient("رد تاني مختلف"),
    ).draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="رسالة واحدة بس",
        provider_message_id="wamid.SAME",
    )

    # A different reply under the same idempotency key is a conflict, and a
    # conflict must never produce a second message.
    assert second["status"] == "failed"

    assert (
        await count_rows(
            db_session,
            "kemet_connector_outbox",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 1
    )


async def test_a_retried_message_is_remembered_once(db_session, identities):
    """A retry must not write what he said a second time.

    The first attempt kept the message in memory and then failed to answer,
    so the provider sends it again. Writing it again reads as him having
    said the same thing twice.
    """
    await seed_connector(db_session, identities)

    for reply in ("رد أول", "رد تاني"):
        await BrainService(
            db_session,
            settings=brain_settings(),
            client=ScriptedClient(reply),
        ).draft_for_inbound(
            account=account_for(identities),
            recipient_id=identities["recipient_id"],
            inbound_text="رسالة واحدة بس",
            provider_message_id="wamid.RETRY",
        )

    assert (
        await count_rows(
            db_session,
            "kemet_memory_items",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 1
    )


async def test_a_retried_reminder_is_created_once(db_session, identities):
    """The reminder is made before the reply, so a retry used to make two.

    One request, two reminders is a double action: he is reminded twice for
    something he asked for once.
    """
    await seed_connector(db_session, identities)

    for reply in ("تمام", "تمام"):
        await BrainService(
            db_session,
            settings=brain_settings(),
            client=ScriptedClient(reply),
        ).draft_for_inbound(
            account=account_for(identities),
            recipient_id=identities["recipient_id"],
            inbound_text="فكرني الساعة 8 بكرة أذاكر",
            provider_message_id="wamid.REMIND",
        )

    assert (
        await count_rows(
            db_session,
            "kemet_reminders",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 1
    )


async def test_a_failed_send_is_logged_loudly(
    db_session,
    identities,
    caplog,
):
    """A reply that failed must not be visible only in the conversation view.

    Counting a failed send as an answer ends the retry loop, which is right,
    but nothing then tells anyone the reply never arrived. It is logged at
    WARNING with the outbox id and the reason, so the deployment log shows it.
    """
    await seed_connector(db_session, identities)
    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=ScriptedClient("رد"),
    )

    async def fails(**kwargs):
        return {"status": "failed", "outbox_id": "outbox-1", "error": "blocked"}

    service._deliver_reply = fails

    with caplog.at_level(logging.WARNING):
        result = await service.draft_for_inbound(
            account=account_for(identities),
            recipient_id=identities["recipient_id"],
            inbound_text="سؤال عادي",
            provider_message_id="wamid.FAILEDSEND",
        )

    assert result["status"] == "failed"
    assert "reply failed to send" in caplog.text
    assert "outbox-1" in caplog.text


async def test_no_key_means_no_draft_and_no_memory(db_session, identities, monkeypatch):
    """مفيش مزوّد موديل متاح خالص (السجل فاضي) — مش «مفيش مفتاح» بس.

    من غير مفتاح الشات بيفضل شغال عن طريق المزوّد المجاني بلا مفتاح
    (Pollinations)، وده متغطي في tests/test_providers.py. اللي بنقيسه هنا
    الحالة اللي مفيش فيها أي مزوّد خالص: لازم تبقى disabled ومفيش أي نداء.
    """
    from app import model_registry

    monkeypatch.setattr(model_registry, "usable", lambda: [])

    await seed_connector(db_session, identities)

    client = ScriptedClient()  # any call would raise
    service = BrainService(
        db_session,
        settings=brain_settings(llm_api_key=""),
        client=client,
    )

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="رسالة عادية",
        provider_message_id="wamid.NOKEY",
    )

    assert result["status"] == "disabled"
    assert client.calls == []
    assert (
        await count_rows(
            db_session,
            "kemet_connector_outbox",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 0
    )
    assert (
        await count_rows(
            db_session,
            "kemet_memory_items",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 0
    )


async def test_model_failure_keeps_the_message_in_memory(db_session, identities):
    await seed_connector(db_session, identities)

    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=ScriptedClient(BrainError("provider is down", status_code=503)),
    )

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="رسالة لازم تتحفظ حتى لو الموديل وقع",
        provider_message_id="wamid.DOWN",
    )

    assert result["status"] == "failed"
    assert (
        await count_rows(
            db_session,
            "kemet_connector_outbox",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 0
    )
    assert (
        await count_rows(
            db_session,
            "kemet_memory_items",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 1
    )


async def test_the_no_reply_marker_creates_no_draft(db_session, identities):
    await seed_connector(db_session, identities)

    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=ScriptedClient("[لا رد]"),
    )

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="إشعار آلي من مزوّد الخدمة",
        provider_message_id="wamid.SPAM",
    )

    assert result["status"] == "skipped"
    assert result["reason"] == "no_reply"
    assert (
        await count_rows(
            db_session,
            "kemet_connector_outbox",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 0
    )


async def test_memory_is_read_back_into_the_prompt(db_session, identities):
    await seed_connector(db_session, identities)

    await MemoryRepository(db_session).create(
        owner_id=identities["owner_id"],
        memory_type="fact",
        content="أحمد في تالتة ثانوي أزهر — دفعة ٢٠٢٧ — وبيذاكر فيزياء بعد المغرب",
    )

    client = ScriptedClient("تمام، هجهزلك جدول المذاكرة.")
    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=client,
    )

    await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="جهزلي جدول مذاكرة للفيزياء",
        provider_message_id="wamid.MEMORY",
    )

    system_content = client.calls[0][0].content
    assert "أحمد في تالتة ثانوي أزهر — دفعة ٢٠٢٧ — وبيذاكر فيزياء بعد المغرب" in system_content
    assert "فيزياء" in system_content


async def test_previous_turns_are_included_in_order(db_session, identities):
    await seed_connector(db_session, identities)

    await db_session.execute(
        text(
            """
            INSERT INTO public.kemet_inbound_messages (
                owner_id, connector_account_id, recipient_id, provider,
                provider_message_id, message_kind, body, created_at
            )
            VALUES (
                :owner_id, :account_id, :recipient_id, 'whatsapp',
                'wamid.OLD1', 'text', 'السلام عليكم', NOW() - interval '2 hours'
            )
            """
        ),
        {
            "owner_id": identities["owner_id"],
            "account_id": identities["account_id"],
            "recipient_id": identities["recipient_id"],
        },
    )
    await db_session.commit()

    client = ScriptedClient("وعليكم السلام، أهلاً بيك.")
    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=client,
    )

    await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="عايز أبدأ",
        provider_message_id="wamid.NEW1",
    )

    messages = client.calls[0]
    assert messages[1].role == "user"
    assert messages[1].content == "السلام عليكم"
    # The inbound text is the last thing said. A no-sources instruction can
    # follow it when the search produced nothing (see
    # test_a_skipped_search_still_tells_the_model_it_has_no_sources).
    assert "عايز أبدأ" in messages[-1].content


async def test_facts_are_extracted_when_enabled(db_session, identities):
    await seed_connector(db_session, identities)

    client = ScriptedClient(
        "تمام يا أحمد، هجهزلك الجدول.",
        "أحمد في تالتة ثانوي أزهر — دفعة ٢٠٢٧\nعنده امتحان فيزياء يوم الأحد",
    )
    service = BrainService(
        db_session,
        settings=brain_settings(llm_extract_memory=True),
        client=client,
    )

    await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text=(
            "أنا أحمد، في تالتة ثانوي أزهر دفعة ٢٠٢٧، وعندي امتحان فيزياء يوم الأحد، "
            "وعايز جدول مذاكرة يناسبني"
        ),
        provider_message_id="wamid.FACTS",
    )

    facts = await MemoryRepository(db_session).search(
        owner_id=identities["owner_id"],
        query="",
        memory_types=["fact"],
    )

    assert len(facts) == 2
    assert all(row["memory_type"] == "fact" for row in facts)
    assert len(client.calls) == 2


async def test_on_demand_draft_uses_the_newest_inbound_message(
    db_session,
    identities,
):
    await seed_connector(db_session, identities)

    await db_session.execute(
        text(
            """
            INSERT INTO public.kemet_inbound_messages (
                owner_id, connector_account_id, recipient_id, provider,
                provider_message_id, message_kind, body, created_at
            )
            VALUES (
                :owner_id, :account_id, :recipient_id, 'whatsapp',
                'wamid.MANUAL1', 'text', 'ممكن تبعتلي الأسئلة؟',
                NOW() - interval '10 minutes'
            )
            """
        ),
        {
            "owner_id": identities["owner_id"],
            "account_id": identities["account_id"],
            "recipient_id": identities["recipient_id"],
        },
    )
    await db_session.commit()

    client = ScriptedClient("أكيد، هبعتها لك بعد شوية.")
    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=client,
    )

    result = await service.draft_for_conversation(
        owner_id=identities["owner_id"],
        connector_account_id=identities["account_id"],
        recipient_id=identities["recipient_id"],
        provider="whatsapp",
        instruction="رد قصير ومهذب",
    )

    assert result["status"] == "drafted"
    assert "الأسئلة" in client.calls[0][-1].content
    assert "رد قصير ومهذب" in client.calls[0][-1].content
    assert result["outbox_id"]


async def test_webhook_helper_reports_disabled_without_a_key(
    db_session_factory,
    db_session,
    identities,
    monkeypatch,
):
    """الويب هوك بيقول disabled لما مفيش أي مزوّد متاح (السجل فاضي)."""
    from app import model_registry
    from app.whatsapp_webhook import draft_replies_for_inbound

    monkeypatch.setattr(model_registry, "usable", lambda: [])

    await seed_connector(db_session, identities)
    await db_session.commit()

    counts = await draft_replies_for_inbound(
        db_session_factory,
        settings=brain_settings(llm_api_key=None),
        items=[
            {
                "account": account_for(identities),
                "recipient_id": identities["recipient_id"],
                "inbound_text": "أهلا",
                "provider_message_id": "wamid.WEBHOOK1",
            }
        ],
    )

    assert counts["disabled"] == 1
    assert counts["drafted"] == 0
    assert (
        await count_rows(
            db_session,
            "kemet_connector_outbox",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 0
    )


async def test_a_provider_error_body_never_reaches_the_log(
    db_session, identities, caplog
):
    """A 401 echoes the key it was given; the log must not keep it."""
    await seed_connector(db_session, identities)

    key = "sk-live-ABCDEFGH12345678"
    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=ScriptedClient(
            BrainError(f"Incorrect API key provided: {key}", status_code=401)
        ),
    )

    with caplog.at_level(logging.WARNING):
        result = await service.draft_for_inbound(
            account=account_for(identities),
            recipient_id=identities["recipient_id"],
            inbound_text="سؤال والموديل بيرفض المفتاح",
            provider_message_id="wamid.KEY",
        )

    assert result["status"] == "failed"
    assert key not in caplog.text


async def test_a_flood_is_answered_instead_of_ignored(db_session, identities):
    """Over the budget is a short line, not silence.

    Silence from a rate limit is indistinguishable from a dead bot, which is
    exactly the complaint. The line is decided here, so no model call is
    spent on it.
    """
    await seed_connector(db_session, identities)
    rate_limit.reset()

    service = BrainService(
        db_session,
        settings=brain_settings(rate_limit_turns_per_minute=1),
        # One scripted answer: a second model call raises, so this also
        # proves the short line costs nothing.
        client=ScriptedClient("تمام"),
    )

    first = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="سؤال أول",
        provider_message_id="wamid.FLOOD1",
    )
    second = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="سؤال تاني بسرعة",
        provider_message_id="wamid.FLOOD2",
    )

    assert first["status"] == "drafted"
    assert second["status"] == "drafted"
    assert second["reply"] == RATE_LIMIT_NOTICE
    assert (
        await count_rows(
            db_session,
            "kemet_connector_outbox",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 2
    )

    rate_limit.reset()


async def test_a_failed_generation_still_gets_words(db_session, identities):
    """The fallback is for a failed generation, not for a deliberate marker."""
    await seed_connector(db_session, identities)

    service = BrainService(
        db_session,
        settings=brain_settings(),
        client=ScriptedClient(""),
    )

    result = await service.draft_for_inbound(
        account=account_for(identities),
        recipient_id=identities["recipient_id"],
        inbound_text="وصلت البيت",
        provider_message_id="wamid.EMPTY1",
    )

    assert result["status"] == "drafted"
    assert result["reply"].strip()
    assert (
        await count_rows(
            db_session,
            "kemet_connector_outbox",
            "owner_id = :owner_id",
            {"owner_id": identities["owner_id"]},
        )
        == 1
    )


async def test_whatsapp_memory_command_is_applied_without_the_model(
    db_session_factory, db_session, identities, monkeypatch
):
    """«صحّح: … → …» على واتساب: بيتنفّذ ويرجّع قسيمة، من غير أي نداء موديل."""
    from app.brain import assistant_memory
    from app.whatsapp_webhook import draft_replies_for_inbound

    await seed_connector(db_session, identities)
    await assistant_memory.ensure_tables(db_session)
    await assistant_memory.remember(db_session, str(identities["owner_id"]), "بيحب القهوة")

    def _boom(*args, **kwargs):
        raise AssertionError("الموديل اتنادى وأمر الذاكرة ماكانش محتاجه")

    import app.model_registry as registry

    monkeypatch.setattr(registry, "usable", _boom)

    counts = await draft_replies_for_inbound(
        db_session_factory,
        settings=brain_settings(),
        items=[
            {
                "account": account_for(identities),
                "recipient_id": identities["recipient_id"],
                "inbound_text": "صحّح: القهوة → الشاي الأخضر",
                "provider_message_id": "wamid.MEM1",
            }
        ],
    )

    assert counts["drafted"] == 1
    row = (
        await db_session.execute(
            text(
                "SELECT payload ->> 'text' AS text, idempotency_key "
                "FROM public.kemet_connector_outbox WHERE owner_id = :o"
            ),
            {"o": identities["owner_id"]},
        )
    ).mappings().first()
    assert "الشاي الأخضر" in row["text"]
    assert row["idempotency_key"].startswith("memory:")

    facts = [f["fact"] for f in await assistant_memory.facts(
        db_session, str(identities["owner_id"]))]
    assert any("الشاي الأخضر" in fact for fact in facts)
    assert all("القهوة" not in fact for fact in facts)
