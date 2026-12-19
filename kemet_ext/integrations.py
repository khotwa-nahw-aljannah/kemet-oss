"""Opt-in, per-service, scoped integrations.

Rules this module enforces, and the tests prove:

* No credential, token, cookie or session is ever accepted or stored. A service
  adapter receives an opaque account label, never a secret.
* A grant exists only after an explicit consent reference from the user, and it
  names one service and the exact actions allowed.
* Every call is checked against the grant: an action outside the scope is
  refused, and a write action needs a write grant.
* Grants expire. An expired grant refuses every call.

Live connection, OAuth, and real service calls are out of scope here on purpose.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

FORBIDDEN_FIELDS = ("token", "secret", "password", "cookie", "session", "api_key", "refresh")


class IntegrationError(RuntimeError):
    """A refused integration operation."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Grant:
    service: str
    actions: frozenset[str]
    allow_write: bool
    consent_ref: str
    granted_at: datetime
    expires_at: datetime
    id: str = field(default_factory=lambda: "grant-" + uuid.uuid4().hex[:10])

    def allows(self, action: str, *, write: bool) -> bool:
        if _now() >= self.expires_at:
            return False
        if action not in self.actions:
            return False
        if write and not self.allow_write:
            return False
        return True

    def public(self) -> dict:
        """What may be shown back to the user. Carries no secret."""
        return {
            "id": self.id,
            "service": self.service,
            "actions": sorted(self.actions),
            "write": self.allow_write,
            "consent_ref": self.consent_ref,
            "expires_at": self.expires_at.isoformat(timespec="seconds"),
        }


class GrantRegistry:
    def __init__(self) -> None:
        self._grants: dict[str, Grant] = {}

    def request(self, service: str, actions: list[str], *, allow_write: bool,
                consent_ref: str, days: int = 30, account_label: str = "") -> Grant:
        if not (consent_ref or "").strip():
            raise IntegrationError("a grant needs an explicit consent reference from the user")
        if not actions:
            raise IntegrationError("a grant needs at least one named action")
        lowered = " ".join([service, account_label, *actions]).lower()
        for word in FORBIDDEN_FIELDS:
            if word in lowered:
                raise IntegrationError("credentials are never part of a grant")
        if days <= 0 or days > 90:
            raise IntegrationError("grant lifetime must be 1 to 90 days")
        grant = Grant(service=service, actions=frozenset(actions), allow_write=allow_write,
                      consent_ref=consent_ref, granted_at=_now(),
                      expires_at=_now() + timedelta(days=days))
        self._grants[grant.id] = grant
        return grant

    def get(self, grant_id: str) -> Grant:
        if grant_id not in self._grants:
            raise IntegrationError(f"no grant {grant_id}")
        return self._grants[grant_id]

    def revoke(self, grant_id: str) -> None:
        self._grants.pop(grant_id, None)

    def list(self) -> list[dict]:
        return [g.public() for g in self._grants.values()]


class MockService:
    """A stand-in for a real service: fixed data, scope checks, call log."""

    def __init__(self, name: str, data: dict, registry: GrantRegistry) -> None:
        self.name = name
        self._data = data
        self._registry = registry
        self.calls: list[tuple[str, bool]] = []

    def call(self, grant_id: str, action: str, *, write: bool = False, payload: dict | None = None):
        grant = self._registry.get(grant_id)
        if grant.service != self.name:
            raise IntegrationError(f"grant is for {grant.service}, not {self.name}")
        if not grant.allows(action, write=write):
            self.calls.append((action, False))
            raise IntegrationError(f"action {action} is outside this grant")
        self.calls.append((action, True))
        handler: Callable[..., object] | None = getattr(self, f"_do_{action}", None)
        if handler is None:
            raise IntegrationError(f"mock has no handler for {action}")
        return handler(**(payload or {}))

    # read-only mock actions
    def _do_list_messages(self, limit: int = 5):
        return self._data.get("messages", [])[:limit]

    def _do_get_profile(self):
        return self._data.get("profile", {})

    # write mock action
    def _do_send_message(self, to: str = "", body: str = ""):
        if not to or not body:
            raise IntegrationError("a message needs a recipient and a body")
        return {"queued": True, "to": to, "body": body, "mock": True}
