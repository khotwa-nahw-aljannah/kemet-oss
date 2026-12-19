"""The Telegram webhook needs an active connector account to bind to.

Without one it answers 503 before doing any work: the bot received his
messages all evening and replied to none of them.
"""

import uuid
from types import SimpleNamespace

from sqlalchemy import text

from app import unified


async def _owner_with_chat(db_session, chat_id="0000000000", status="revoked"):
    """صاحب الحساب + حساب تيليجرام (متقفل افتراضيًا) + الشات بتاعه."""
    owner_id = uuid.uuid4()
    account_id = uuid.uuid4()
    await db_session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"),
        {"i": owner_id, "e": f"o-{owner_id.hex[:6]}@example.com"},
    )
    await db_session.execute(
        text(
            "INSERT INTO kemet_connector_accounts "
            "(id, owner_id, provider, external_account_id, display_name, "
            " credential_ref, status) "
            "VALUES (:i, :o, 'telegram', :c, 'Telegram', 'db://telegram/x', :s)"
        ),
        {"i": account_id, "o": owner_id, "c": chat_id, "s": status},
    )
    await db_session.execute(
        text(
            "INSERT INTO kemet_trusted_recipients "
            "(id, owner_id, provider, provider_recipient_id, display_name, "
            " connector_account_id, verified_at) "
            "VALUES (:i, :o, 'telegram', :c, 'أحمد', :a, now())"
        ),
        {"i": uuid.uuid4(), "o": owner_id, "c": chat_id, "a": account_id},
    )
    await db_session.commit()
    return owner_id


async def test_the_missing_telegram_account_is_created(db_session, monkeypatch):
    from app import provider_credentials

    await _owner_with_chat(db_session)
    made = {}

    async def fake_candidates(self, provider, field):
        return ["123:abc"]

    async def fake_ensure(self, owner_id, provider, *, external_account_id,
                          display_name):
        made.update(owner=str(owner_id), provider=provider,
                    chat=external_account_id)
        return uuid.uuid4()

    monkeypatch.setattr(provider_credentials.ProviderCredentials, "candidates", fake_candidates)
    monkeypatch.setattr(provider_credentials.ProviderCredentials, "ensure_account", fake_ensure)

    settings = SimpleNamespace(auto_reply_chat_id="0000000000")
    account_id = await unified.ensure_telegram_connector(db_session, settings=settings)

    assert account_id
    assert made == {"owner": made["owner"], "provider": "telegram",
                    "chat": "0000000000"}


async def test_an_existing_active_account_is_left_alone(db_session, monkeypatch):
    from app import provider_credentials

    await _owner_with_chat(db_session, status="active")

    async def boom(*args, **kwargs):
        raise AssertionError("ماكانش المفروض نعمل حساب جديد")

    monkeypatch.setattr(provider_credentials.ProviderCredentials, "ensure_account", boom)

    settings = SimpleNamespace(auto_reply_chat_id="0000000000")
    assert await unified.ensure_telegram_connector(db_session, settings=settings)


async def test_an_environment_token_counts_as_a_bot_token(db_session, monkeypatch):
    """التوكن في البيئة مش في القاعدة: لازم الحساب يتصل برضه."""
    from app import provider_credentials

    await _owner_with_chat(db_session)
    made = {}

    async def env_candidates(self, provider, field):
        return ["999:env"]

    async def fake_ensure(self, owner_id, provider, *, external_account_id,
                          display_name):
        made["chat"] = external_account_id
        return uuid.uuid4()

    monkeypatch.setattr(provider_credentials.ProviderCredentials, "candidates", env_candidates)
    monkeypatch.setattr(provider_credentials.ProviderCredentials, "ensure_account", fake_ensure)

    settings = SimpleNamespace(auto_reply_chat_id="0000000000")
    assert await unified.ensure_telegram_connector(db_session, settings=settings)
    assert made["chat"] == "0000000000"


async def test_an_environment_token_creates_the_account_with_its_env_reference(
    db_session, monkeypatch
):
    """التوكن على النسخة الشغالة في البيئة: الصف بيتعمل بمرجع env://."""
    import os

    from app import connector_accounts

    await _owner_with_chat(db_session)
    monkeypatch.setenv("KEMET_SECRET_TELEGRAM_PRIMARY", "123:env-token")
    made = {}

    async def fake_create(self, **kwargs):
        made.update(kwargs)
        return {"id": uuid.uuid4()}

    monkeypatch.setattr(connector_accounts.ConnectorAccountsRepository, "create", fake_create)

    settings = SimpleNamespace(auto_reply_chat_id="0000000000")
    account_id = await unified.ensure_telegram_connector(db_session, settings=settings)

    assert account_id
    assert made["credential_ref"] == "env://KEMET_SECRET_TELEGRAM_PRIMARY"
    assert made["external_account_id"] == "0000000000"
    assert made["provider"] == "telegram"
    os.environ.pop("KEMET_SECRET_TELEGRAM_PRIMARY", None)
