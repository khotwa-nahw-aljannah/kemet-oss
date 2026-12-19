"""البند ٢: تيليجرام + واتساب + التطبيق = شخص واحد بنفس الذاكرة.

الدليل المطلوب: نفس الشخص على قناتين بيشوف نفس الذاكرة، ومحدش تاني بيشوفها.

القاعدة الافتراضية اللي بنختبرها كمان: من غير ربط موثّق، كل (قناة، معرّف)
شخص لوحده. الربط بيحصل بكود بيتولد على قناة وبيتكتب على التانية — مش
بالتشابه، عشان نفس الرقم على قناتين مش دليل على نفس الشخص.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import text

from app import person_identity, student_memory


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


OWNER = uuid.UUID("11111111-1111-1111-1111-111111111111")
OTHER_OWNER = uuid.UUID("22222222-2222-2222-2222-222222222222")
PERSON = uuid.UUID("33333333-3333-3333-3333-333333333333")
WA = "+201000000001"
TG = "555000111"


async def _link_two_channels(session, owner=OWNER, person=PERSON, wa=WA, tg=TG):
    """الربط الحقيقي: كود على واتساب، واتكتب على تيليجرام."""
    started = await person_identity.start_link(session, owner, person, "whatsapp", wa)
    return await person_identity.confirm_link(
        session, owner, started["code"], "telegram", tg
    )


async def test_one_person_on_two_channels_reads_one_memory(db_session):
    linked = await _link_two_channels(db_session)
    assert linked["person_id"] == str(PERSON)
    assert linked["channels"] == ["telegram", "whatsapp"]

    # سأل على واتساب، والذاكرة اتسجلت على الشخص.
    scope_wa = await person_identity.memory_scope(db_session, OWNER, "whatsapp", WA)
    assert scope_wa["linked"] is True
    await student_memory.record(
        db_session, "whatsapp", WA, question="إيه أنواع العصبات؟",
        topic="الفقه", owner_id=OWNER, person_id=scope_wa["person_id"],
    )

    # وجاء على تيليجرام: نفس الذاكرة بالحرف.
    scope_tg = await person_identity.memory_scope(db_session, OWNER, "telegram", TG)
    assert scope_tg["key"] == scope_wa["key"]
    memory = await student_memory.load(
        db_session, "telegram", TG, person_id=scope_tg["person_id"]
    )
    assert memory["asked_count"] == 1
    assert memory["topics"] == {"الفقه": 1}
    assert memory["recent"][0]["q"] == "إيه أنواع العصبات؟"
    # وبيقراها الموديل: السطر اللي بيربط السؤال اللي فات بالحالي.
    assert student_memory.context_line(memory, "الفقه")


async def test_without_a_link_two_channels_stay_two_people(db_session):
    """الافتراضي قبل أي ربط: معرّف تيليجرام مايشوفش ذاكرة واتساب."""
    await student_memory.record(
        db_session, "whatsapp", WA, question="سؤال واتساب", topic="الفقه",
        owner_id=OWNER,
    )
    wa_memory = await student_memory.load(db_session, "whatsapp", WA)
    tg_memory = await student_memory.load(db_session, "telegram", TG)
    assert wa_memory["asked_count"] == 1
    assert tg_memory["asked_count"] == 0
    # ومفاتيحهم مختلفة: مفيش تصادم حتى لو نفس الرقم اتكتب على القناتين.
    assert student_memory.student_key("whatsapp", WA) != student_memory.student_key(
        "telegram", WA
    )


async def test_the_code_must_be_typed_on_another_channel(db_session):
    started = await person_identity.start_link(db_session, OWNER, PERSON, "whatsapp", WA)
    with pytest.raises(person_identity.LinkError):
        await person_identity.confirm_link(
            db_session, OWNER, started["code"], "whatsapp", WA
        )
    # ولسه مش مربوط.
    assert await person_identity.person_for(db_session, OWNER, "whatsapp", WA) is None


async def test_a_code_works_once(db_session):
    started = await person_identity.start_link(db_session, OWNER, PERSON, "whatsapp", WA)
    await person_identity.confirm_link(
        db_session, OWNER, started["code"], "telegram", TG
    )
    with pytest.raises(person_identity.LinkError):
        await person_identity.confirm_link(
            db_session, OWNER, started["code"], "app", "app-handle-1"
        )


async def test_a_wrong_code_is_refused_and_burns_the_open_codes(db_session):
    started = await person_identity.start_link(db_session, OWNER, PERSON, "whatsapp", WA)
    for _ in range(person_identity.MAX_ATTEMPTS):
        with pytest.raises(person_identity.LinkError):
            await person_identity.confirm_link(
                db_session, OWNER, "deadbeef", "telegram", TG
            )
    # الكود الصح بعد ٥ محاولات غلط محروق: التخمين مش مفتوح للأبد.
    with pytest.raises(person_identity.LinkError):
        await person_identity.confirm_link(
            db_session, OWNER, started["code"], "telegram", TG
        )


async def test_an_expired_code_is_refused(db_session):
    started = await person_identity.start_link(db_session, OWNER, PERSON, "whatsapp", WA)
    await db_session.execute(
        text(
            "UPDATE public.kemet_person_link_codes "
            "SET expires_at = :past WHERE owner_id = :owner"
        ),
        {"past": datetime.now(timezone.utc) - timedelta(minutes=1), "owner": OWNER},
    )
    await db_session.commit()
    with pytest.raises(person_identity.LinkError):
        await person_identity.confirm_link(
            db_session, OWNER, started["code"], "telegram", TG
        )


async def test_a_handle_already_linked_to_someone_does_not_move(db_session):
    await person_identity.link(db_session, OWNER, PERSON, "telegram", TG)
    with pytest.raises(person_identity.LinkError):
        await person_identity.link(
            db_session, OWNER, uuid.uuid4(), "telegram", TG
        )


async def test_a_code_from_another_owner_is_not_accepted(db_session):
    started = await person_identity.start_link(db_session, OWNER, PERSON, "whatsapp", WA)
    with pytest.raises(person_identity.LinkError):
        await person_identity.confirm_link(
            db_session, OTHER_OWNER, started["code"], "telegram", TG
        )


async def test_unlinking_returns_the_channel_to_its_own_memory(db_session):
    await _link_two_channels(db_session)
    assert await person_identity.unlink(db_session, OWNER, "telegram", TG) is True
    scope = await person_identity.memory_scope(db_session, OWNER, "telegram", TG)
    assert scope["linked"] is False
    assert scope["key"] == student_memory.student_key("telegram", TG)


async def test_the_followup_path_uses_the_person_scope_when_unified(
    db_session, monkeypatch
):
    """الوصل الفعلي: مسار المتابعة بيقرا الذاكرة بمفتاح الشخص مش القناة."""
    from app import search_followup
    from app.config import settings

    monkeypatch.setattr(settings, "unified_channels", True, raising=False)

    async def fake_person(session, *, owner_id, recipient_id):
        return PERSON

    from app import unified

    monkeypatch.setattr(unified, "person_for_recipient", fake_person)
    row = {"owner_id": str(OWNER), "recipient_id": uuid.uuid4()}
    assert await search_followup.person_scope_for(db_session, row) == PERSON

    monkeypatch.setattr(settings, "unified_channels", False, raising=False)
    assert await search_followup.person_scope_for(db_session, row) is None


async def test_one_question_across_a_bucket_edge_is_still_one_turn(db_session):
    """نفس السؤال على قناتين، والاتنين على حافة باكت: رد واحد مش ردّين.

    النافذة ٣ دقايق، والصفوف متخزنة في باكتات. سؤال الساعة ١٢:٠٢:٥٩
    وسؤال تاني ١٢:٠٣:٠١ كانوا بيقعوا في باكتين، فالرد كان بيتكرر.
    """
    from datetime import datetime

    from app import unified

    await db_session.execute(
        text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": OWNER}
    )
    await db_session.commit()

    edge = unified.bucket_for(datetime(2026, 12, 16, 12, 2, 0, tzinfo=timezone.utc))
    after = edge + timedelta(minutes=unified.DEDUPE_WINDOW_MINUTES)

    first = await unified.open_or_new_turn(
        db_session, owner_id=OWNER, person_id=PERSON, text_body="انت فين؟",
        provider="telegram", bucket=edge,
    )
    second = await unified.open_or_new_turn(
        db_session, owner_id=OWNER, person_id=PERSON, text_body="انت فين؟",
        provider="whatsapp", bucket=after,
    )
    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert second["id"] == first["id"]

    third = await unified.open_or_new_turn(
        db_session, owner_id=OWNER, person_id=PERSON, text_body="وانت فين دلوقتي؟",
        provider="whatsapp", bucket=after,
    )
    assert third["duplicate"] is False
