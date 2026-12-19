"""البند ٣: ذاكرة على كل أجهزته، و«السيرفر مايقدرش يقرا بياناتي».

الدليل مش كلام: بنكتب بند في ذاكرة خاصة على «جهاز»، بنبعت الصندوق للسيرفر،
وبنسأل قاعدة البيانات نفسها: النص موجود؟ لأ. وبعدها «جهاز تاني» بنفس عبارة
الاسترداد بيفتح الصندوق ويلاقي البند.

الحد اللي بيتقال صريح في آخر الملف: ده بيحمي التخزين. اللي بيتبعت للموديل
وقت السؤال بيفكّه الجهاز للدور ده بس.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text

from app import vault_sync
from kemet_ext import localstore, private_memory

OWNER = uuid.UUID("44444444-4444-4444-4444-444444444444")
PASSPHRASE = "عبارة-استرداد-طويلة-للاختبار-١٢٣"
SECRET = "بنت خالتي اسمها سلمى وبتراجع معايا الكيمياء"


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(db_session_factory):
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def device_a(tmp_path: Path) -> localstore.Vault:
    return localstore.Vault.create(str(tmp_path / "a.vault"), PASSPHRASE)


async def test_the_server_stores_a_box_it_cannot_read(db_session, device_a):
    private_memory.remember(device_a, SECRET, source="أنا قلت")
    stored = await vault_sync.put_box(
        db_session, OWNER, device_a.blob_for_server(), generation=device_a.generation
    )
    assert stored["generation"] == device_a.generation

    # السؤال الحقيقي: النص موجود في القاعدة؟
    row = (
        await db_session.execute(
            text("SELECT blob FROM public.kemet_vault_boxes WHERE owner_id = :owner"),
            {"owner": OWNER},
        )
    ).scalar()
    assert row and SECRET not in row and "سلمى" not in row
    # ومفيش عمود مفتاح في الجدول أصلاً.
    columns = {
        r[0]
        for r in (
            await db_session.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'kemet_vault_boxes'"
                )
            )
        ).all()
    }
    assert not {"key", "kek", "passphrase"} & columns


async def test_the_same_memory_appears_on_a_second_device(db_session, device_a, tmp_path):
    private_memory.remember(device_a, SECRET, source="أنا قلت")
    private_memory.remember(device_a, "ميعاده يوم الأحد الساعة ٦", source="أنا قلت")
    await vault_sync.put_box(
        db_session, OWNER, device_a.blob_for_server(), generation=device_a.generation
    )

    box = await vault_sync.get_box(db_session, OWNER)
    device_b = localstore.Vault.from_blob(
        box["blob"], PASSPHRASE, str(tmp_path / "b.vault")
    )
    found = private_memory.recall(device_b, "سلمى كيمياء")
    assert found and found[0]["text"] == SECRET
    assert len(private_memory.items(device_b)) == 2
    # والبلوك اللي بيتحط في الطلب بيطلع من الجهاز، وفيه البند.
    assert SECRET in private_memory.context_block(device_b, "سلمى")


async def test_a_wrong_passphrase_opens_nothing(db_session, device_a, tmp_path):
    private_memory.remember(device_a, SECRET)
    await vault_sync.put_box(
        db_session, OWNER, device_a.blob_for_server(), generation=device_a.generation
    )
    box = await vault_sync.get_box(db_session, OWNER)
    with pytest.raises(localstore.VaultError):
        localstore.Vault.from_blob(
            box["blob"], "عبارة-تانية-طويلة-خالص-٩٩٩", str(tmp_path / "c.vault")
        )


def test_the_server_module_has_no_decryption_path():
    """الحد مكتوب في الكود: ملف السيرفر مالوش أي دالة فك.

    بنفحص شجرة الكود نفسها (مش النصوص): أسماء الدوال المستخدمة، والوحدات
    اللي بيتعمل لها import. لو حد ضاف مسار فك للسيرفر بكرة، الاختبار ده
    بيسقط قبل ما الصندوق يبقى قابل للقراءة.
    """
    import ast

    tree = ast.parse(Path(vault_sync.__file__).read_text(encoding="utf-8"))
    used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    used |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert not ({"open_sealed", "seal", "derive_key", "scrypt"} & used)

    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            modules.add(node.module or "")
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
    assert not {"kemet_ext.privacy", "kemet_ext.localstore", "secrets"} & modules


async def test_a_plaintext_box_is_refused(db_session):
    """لو جهاز بعت السجلات زي ما هي (نسي يشفّر) السيرفر بيرفضها."""
    import base64
    import json

    header = json.dumps(
        {"v": 1, "gen": 1, "salt": base64.b64encode(b"0" * 16).decode()}
    ).encode("utf-8")
    plain = json.dumps({"records": {"private:memory:1": {"v": SECRET}}}).encode("utf-8")
    blob = base64.b64encode(header + b"\n" + base64.b64encode(plain)).decode()
    with pytest.raises(vault_sync.BoxError):
        await vault_sync.put_box(db_session, OWNER, blob)


async def test_an_older_box_does_not_overwrite_a_newer_one(db_session, device_a):
    private_memory.remember(device_a, SECRET)
    await vault_sync.put_box(
        db_session, OWNER, device_a.blob_for_server(), generation=device_a.generation
    )
    older = device_a.generation - 1
    with pytest.raises(vault_sync.BoxError):
        await vault_sync.put_box(
            db_session, OWNER, device_a.blob_for_server(), generation=older
        )


async def test_a_newer_box_replaces_the_old_one(db_session, device_a):
    private_memory.remember(device_a, SECRET)
    await vault_sync.put_box(
        db_session, OWNER, device_a.blob_for_server(), generation=device_a.generation
    )
    private_memory.remember(device_a, "حاجة تانية خالص")
    newer = device_a.generation
    await vault_sync.put_box(
        db_session, OWNER, device_a.blob_for_server(), generation=newer
    )
    box = await vault_sync.get_box(db_session, OWNER)
    assert box["generation"] == newer


async def test_deleting_private_memory_does_not_come_back(db_session, device_a, tmp_path):
    """الحذف بيحط شاهد: جهاز تاني عنده نسخة قديمة مايرجّعش البند."""
    private_memory.remember(device_a, SECRET)
    old_blob = device_a.blob_for_server()
    assert private_memory.forget(device_a, "سلمى") == 1

    device_b = localstore.Vault.from_blob(
        old_blob, PASSPHRASE, str(tmp_path / "d.vault")
    )
    assert private_memory.items(device_b), "الجهاز القديم عنده البند قبل الدمج"
    device_a.merge(device_b)
    assert private_memory.items(device_a) == []


def test_the_limits_are_written_down():
    limits = private_memory.limits()
    assert "server" in limits and "مايقدرش" in limits["server"]
    assert "lost_passphrase" in limits
    assert "offline" in limits


async def test_the_endpoint_stores_and_returns_the_same_closed_box(
    db_session_factory, device_a
):
    """المسار الحقيقي: الجهاز بيرفع صندوقه، وجهاز تاني بينزّله — مقفول زي ما هو."""
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.db import get_session
    from app.routes.vault_routes import router as vault_router
    from app.security import get_current_user

    private_memory.remember(device_a, SECRET)
    app = FastAPI()
    app.include_router(vault_router)

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=str(OWNER))

    blob = device_a.blob_for_server()
    # مدير السياق بيقفل بوابة الاختبار: جلسة سايبة مفتوحة بتمنع TRUNCATE
    # الجداول قبل الاختبار اللي بعده.
    with TestClient(app) as client:
        posted = client.post(
            "/api/vault/box", json={"blob": blob, "generation": device_a.generation}
        )
        assert posted.status_code == 200, posted.text
        fetched = client.get("/api/vault/box")
        assert fetched.status_code == 200
        assert fetched.json()["blob"] == blob
        assert SECRET not in fetched.text
