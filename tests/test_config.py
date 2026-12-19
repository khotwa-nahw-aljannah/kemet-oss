from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Settings


def _settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def test_samesite_none_requires_secure_cookies():
    """
    A SameSite=None cookie without Secure is dropped by browsers, so the
    login looks successful and every later request is anonymous. The
    configuration must refuse to load instead.
    """
    with pytest.raises(ValidationError) as error:
        _settings(KEMET_SESSION_SAMESITE="none", KEMET_SESSION_SECURE="false")

    assert "KEMET_SESSION_SECURE" in str(error.value)


def test_samesite_none_is_allowed_when_secure():
    settings = _settings(KEMET_SESSION_SAMESITE="none", KEMET_SESSION_SECURE="true")

    assert settings.session_samesite == "none"
    assert settings.session_secure is True


def test_default_cookie_policy_stays_local_friendly():
    settings = _settings()

    assert settings.session_samesite == "lax"
    assert settings.session_secure is False
