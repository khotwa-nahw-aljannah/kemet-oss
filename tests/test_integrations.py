from datetime import datetime, timedelta, timezone

import pytest

from kemet_ext.integrations import GrantRegistry, IntegrationError, MockService


def registry():
    return GrantRegistry()


def test_a_grant_needs_consent_and_named_actions():
    r = registry()
    with pytest.raises(IntegrationError):
        r.request("gmail", ["list_messages"], allow_write=False, consent_ref="")
    with pytest.raises(IntegrationError):
        r.request("gmail", [], allow_write=False, consent_ref="telegram:107666153")


def test_credentials_are_refused_anywhere_in_a_grant():
    r = registry()
    with pytest.raises(IntegrationError):
        r.request("gmail", ["list_messages"], allow_write=False,
                  consent_ref="telegram:1", account_label="oauth_token_abc")


def test_a_grant_carries_no_secret_field():
    r = registry()
    g = r.request("gmail", ["list_messages"], allow_write=False, consent_ref="telegram:1")
    public = g.public()
    for word in ("token", "secret", "password", "cookie", "session"):
        assert word not in " ".join(public.keys()).lower()


def test_an_action_outside_the_scope_is_refused():
    r = registry()
    g = r.request("gmail", ["list_messages"], allow_write=False, consent_ref="telegram:1")
    svc = MockService("gmail", {"messages": ["a"]}, r)
    with pytest.raises(IntegrationError):
        svc.call(g.id, "send_message", write=True, payload={"to": "x", "body": "y"})
    assert svc.calls == [("send_message", False)]


def test_a_read_grant_allows_the_read_action():
    r = registry()
    g = r.request("gmail", ["list_messages"], allow_write=False, consent_ref="telegram:1")
    svc = MockService("gmail", {"messages": ["a", "b"]}, r)
    assert svc.call(g.id, "list_messages", payload={"limit": 1}) == ["a"]


def test_a_write_needs_a_write_grant():
    r = registry()
    g = r.request("gmail", ["send_message"], allow_write=False, consent_ref="telegram:1")
    svc = MockService("gmail", {}, r)
    with pytest.raises(IntegrationError):
        svc.call(g.id, "send_message", write=True, payload={"to": "x", "body": "y"})
    g2 = r.request("gmail", ["send_message"], allow_write=True, consent_ref="telegram:2")
    assert svc.call(g2.id, "send_message", write=True, payload={"to": "x", "body": "y"})["mock"] is True


def test_a_grant_for_one_service_cannot_call_another():
    r = registry()
    g = r.request("gmail", ["list_messages"], allow_write=False, consent_ref="telegram:1")
    with pytest.raises(IntegrationError):
        MockService("github", {}, r).call(g.id, "list_messages")


def test_an_expired_grant_refuses():
    r = registry()
    g = r.request("gmail", ["list_messages"], allow_write=False, consent_ref="telegram:1")
    expired = type(g)(service=g.service, actions=g.actions, allow_write=g.allow_write,
                      consent_ref=g.consent_ref, granted_at=g.granted_at,
                      expires_at=datetime.now(timezone.utc) - timedelta(seconds=1), id=g.id)
    r._grants[g.id] = expired
    with pytest.raises(IntegrationError):
        MockService("gmail", {"messages": ["a"]}, r).call(g.id, "list_messages")


def test_revoking_removes_the_grant():
    r = registry()
    g = r.request("gmail", ["list_messages"], allow_write=False, consent_ref="telegram:1")
    r.revoke(g.id)
    with pytest.raises(IntegrationError):
        MockService("gmail", {}, r).call(g.id, "list_messages")


def test_a_lifetime_beyond_ninety_days_is_refused():
    with pytest.raises(IntegrationError):
        registry().request("gmail", ["list_messages"], allow_write=False,
                           consent_ref="telegram:1", days=120)
