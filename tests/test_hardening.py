"""تقوية من قايمة بيربليكسيتي غير المتحققة: SSRF، مفتاح في repr، وذاكرة بتنضّف."""
from __future__ import annotations

import pytest

from kemet_ext import browser_agent, localstore, model_call, server_privacy
from kemet_ext.providers import ProviderError
from kemet_ext.router import ProviderInfo, Router


def _router():
    return Router(catalog=(ProviderInfo("only", ("chat",), True, "https://example.com"),))


# ------------------------------------------------------------------ SSRF
@pytest.mark.parametrize("url", [
    "http://localhost/admin",
    "http://127.0.0.1:8000/",
    "http://169.254.169.254/latest/meta-data/",
    "http://10.0.0.5/",
    "http://192.168.1.1/",
    "http://[::1]/",
    "file:///etc/passwd",
    "javascript:alert(1)",
    "http://user:pass@example.com/",
    "http://box.internal/",
    "http://printer.local/",
])
# بند المراجعة px-3-2 — الدليل على إنه مقفول
def test_unsafe_urls_are_refused(url):
    ok, why = browser_agent.safe_url(url)
    assert ok is False and why


def _public_dns(*_args, **_kwargs):
    return [(2, 1, 6, "", ("93.184.216.34", 0))]


PUBLIC_DNS = _public_dns


@pytest.mark.parametrize("url", [
    "https://example.com/page",
    "http://news.example.org/a?b=1",
    "https://sub.example.co.uk/",
])
def test_normal_public_urls_pass(url):
    assert browser_agent.safe_url(url, resolver=PUBLIC_DNS)[0] is True


def test_a_private_url_is_not_allowed_even_with_an_empty_policy():
    assert browser_agent.domain_allowed("http://127.0.0.1/", browser_agent.DEFAULT_POLICY) is False


# ------------------------------------------------------------- المفتاح
# بند المراجعة px-2-5 — الدليل على إنه مقفول
def test_the_vault_never_prints_its_key(tmp_path):
    vault = localstore.Vault.create(str(tmp_path / "v.bin"), "عبارة طويلة للسري")
    assert repr(vault.key) not in repr(vault)
    assert "key" not in repr(vault) or "..." in repr(vault)


# ------------------------------------------------------- تنضيف الذاكرة
def test_memory_lines_are_redacted_before_the_provider():
    seen = {}

    def transport(info, prompt):
        seen["prompt"] = prompt
        return "تمام"

    model = model_call.build(
        _router(), transport,
        system="اتكلم مصري، ورقم صاحب الحساب 01000000000",
        memory=("إيميله ahmed@example.com", "بيسكن في القاهرة"),
    )
    model("السؤال")
    prompt = seen["prompt"]
    assert "01000000000" not in prompt
    assert "ahmed@example.com" not in prompt
    assert "بيسكن في القاهرة" in prompt


# ------------------------------------------------- بوابة الموافقة بالفعل
def test_an_unknown_action_needs_approval_even_with_harmless_words():
    step = browser_agent.Step(action="rename_widget", target="#x", text="تسمية جديدة")
    assert browser_agent.needs_approval(step)


def test_read_only_actions_do_not_need_approval():
    for action in ("goto", "read", "scroll", "screenshot", "extract"):
        assert browser_agent.needs_approval(browser_agent.Step(action=action, target="x")) == ""


# بند المراجعة px-3-3 — الدليل على إنه مقفول
def test_a_click_or_a_typing_step_needs_approval_even_with_a_harmless_label():
    for action in ("click", "type"):
        step = browser_agent.Step(action=action, target="#continue", text="متابعة")
        assert browser_agent.needs_approval(step)


def test_a_click_on_a_paying_button_needs_approval():
    step = browser_agent.Step(action="click", target="#pay-now", text="تأكيد الدفع")
    assert browser_agent.needs_approval(step)


def test_an_agent_stops_before_a_private_url_and_never_calls_the_driver():
    class Driver:
        def __init__(self):
            self.calls = []

        def goto(self, url):
            self.calls.append(url)

    driver = Driver()
    agent = browser_agent.Agent(driver=driver)
    result = agent.run([browser_agent.Step(action="goto", target="http://169.254.169.254/latest")])
    assert result.stopped == "blocked"
    assert driver.calls == []


def test_a_name_that_resolves_inside_the_network_is_refused():
    def inside(*_args, **_kwargs):
        return [(2, 1, 6, "", ("10.0.0.7", 0))]
    ok, why = browser_agent.safe_url("https://looks-public.example/", resolver=inside)
    assert ok is False and "داخلي" in why


def test_a_name_that_does_not_resolve_is_refused():
    ok, why = browser_agent.safe_url("https://nope.example/", resolver=lambda *_a, **_k: [])
    assert ok is False and "مش بيتحل" in why
