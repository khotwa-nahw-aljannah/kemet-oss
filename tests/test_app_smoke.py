"""The application must actually start.

The connector tests build a tiny FastAPI app around one router, so they never
imported app.main. That hid three separate startup blockers (a settings name
mismatch in app/db.py, a missing email-validator dependency, and a module that
called app.include_router at import time with no app in scope), plus a
Telegram webhook router that was never included.
"""

import contextlib
import os

import pytest
from fastapi.testclient import TestClient


@contextlib.contextmanager
def _smoke_secret(secret: str = "smoke-secret"):
    """Lend the webhook a secret for as long as this module runs, and no longer.

    app/config.py builds one Settings object at import time and every module
    that does `from app.config import settings` keeps that same object, so a
    test file imported earlier in the session has already frozen it without
    the secret. That is why the object is patched rather than the environment.
    Both are restored afterwards: a value this test invented must not outlive
    it, or the next module measures a secret it never set.
    """
    previous_env = os.environ.get("KEMET_TELEGRAM_WEBHOOK_SECRET")
    os.environ["KEMET_TELEGRAM_WEBHOOK_SECRET"] = secret

    from app.config import settings

    previous_value = settings.telegram_webhook_secret
    settings.telegram_webhook_secret = secret
    try:
        yield
    finally:
        settings.telegram_webhook_secret = (
            previous_value if previous_env is not None else None
        )
        if previous_env is None:
            os.environ.pop("KEMET_TELEGRAM_WEBHOOK_SECRET", None)
        else:
            os.environ["KEMET_TELEGRAM_WEBHOOK_SECRET"] = previous_env


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("KEMET_DATABASE_URL", os.environ.get("KEMET_TEST_DATABASE_URL", ""))

    with _smoke_secret():
        from app.main import app

        yield TestClient(app, raise_server_exceptions=False)


def test_health_endpoint_answers(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_telegram_webhook_route_is_registered(client):
    response = client.post(
        "/webhooks/telegram",
        content=b'{"update_id": 1}',
        headers={
            "X-Telegram-Bot-Api-Secret-Token": "definitely-wrong",
            "Content-Type": "application/json",
        },
    )

    # 401 proves the route exists and checks the secret; 405 would mean the
    # router was never included.
    assert response.status_code == 401


def test_telegram_webhook_rejects_oversized_body_before_reading(client):
    from app.config import settings

    oversized = b'{"x":"' + b"a" * (settings.max_request_bytes + 10) + b'"}'

    response = client.post(
        "/webhooks/telegram",
        content=oversized,
        headers={
            "X-Telegram-Bot-Api-Secret-Token": os.environ.get(
                "KEMET_TELEGRAM_WEBHOOK_SECRET", ""
            ),
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 413


def test_the_webhook_secret_reaches_the_object_the_route_reads(client):
    """A full-suite run must not leave the route seeing no secret.

    app/config.py builds one Settings object at import time, and every module
    that does `from app.config import settings` keeps that same object. A test
    file imported earlier in the session freezes it without the secret, so
    setting the environment variable inside this fixture is too late and the
    route answers 503 for every request instead of checking the secret. The
    fixture has to patch the object the route reads, not the environment.
    """
    from app import telegram_webhook
    from app.config import settings

    assert settings.telegram_webhook_secret == "smoke-secret"
    assert telegram_webhook.settings is settings


def test_cors_allows_the_csrf_header_the_app_actually_reads():
    """
    The browser sends the CSRF header named in settings; if CORS does not
    allow that exact name, a cross-origin request fails preflight before
    the CSRF check ever runs.
    """
    from starlette.middleware.cors import CORSMiddleware

    from app.config import settings
    from app.main import app

    cors_layers = [
        middleware
        for middleware in app.user_middleware
        if middleware.cls is CORSMiddleware
    ]

    assert cors_layers, "CORS middleware is not installed"

    allow_headers = {
        header.lower() for header in cors_layers[0].kwargs["allow_headers"]
    }

    assert settings.csrf_header_name.lower() in allow_headers
