"""A secret one test invents must not be there for the next one.

This proves nothing on its own: it only means something in a full-session
run, where tests/test_app_smoke.py has already lent the webhook a secret.
"""

from __future__ import annotations

import os


def test_the_smoke_secret_does_not_outlive_the_module_that_lent_it():
    from app.config import settings

    assert os.environ.get("KEMET_TELEGRAM_WEBHOOK_SECRET") is None
    assert settings.telegram_webhook_secret is None
