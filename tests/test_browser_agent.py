"""وكيل المتصفح: سقف خطوات، إيقاف فوري، وصورة بعد كل خطوة، وموافقة قبل الدفع."""
from __future__ import annotations

import os

import pytest

from kemet_ext import browser_agent as ba


class FakeDriver:
    """مشغّل مزيّف، بس بيوضّح عنوانه زي المشغّل الحقيقي (d14-4)."""

    def __init__(self, fail_on=None, url="https://example.com/"):
        self.calls = []
        self.fail_on = fail_on
        self._url = url

    @property
    def current_url(self):
        return self._url

    def _maybe_fail(self, name):
        if self.fail_on == name:
            raise RuntimeError("الصفحة مش موجودة")

    def goto(self, url):
        self._maybe_fail("goto")
        self._url = url
        self.calls.append(("goto", url))

    def click(self, selector):
        self._maybe_fail("click")
        self.calls.append(("click", selector))

    def type(self, selector, text):
        self._maybe_fail("type")
        self.calls.append(("type", selector, text))

    def scroll(self, dy):
        self.calls.append(("scroll", dy))

    def text(self):
        self.calls.append(("text",))
        return "نص الصفحة"

    def screenshot(self):
        self.calls.append(("screenshot",))
        return b"PNGDATA"


def test_every_step_records_a_screenshot():
    driver = FakeDriver()
    result = ba.Agent(driver).run([ba.Step("goto", "https://example.com"),
                                   ba.Step("read")])
    assert result.ok is True
    assert len(result.steps) == 2
    assert all(step.screenshot == b"PNGDATA" for step in result.steps)
    assert [c[0] for c in driver.calls].count("screenshot") == 2


def test_screenshots_are_written_in_order(tmp_path):
    driver = FakeDriver()
    ba.Agent(driver, out_dir=str(tmp_path)).run(
        [ba.Step("goto", "https://example.com"), ba.Step("read")]
    )
    names = sorted(os.listdir(tmp_path))
    assert names == ["step-01.png", "step-02.png"]


def test_the_step_cap_stops_the_run():
    driver = FakeDriver()
    steps = [ba.Step("read") for _ in range(6)]
    result = ba.Agent(driver, policy=ba.Policy(max_steps=3)).run(steps)
    assert result.stopped == "cap"
    assert len([s for s in result.steps if s.ok]) == 3
    assert "سقف" in result.line()


def test_emergency_stop_is_checked_before_each_step():
    driver = FakeDriver()
    agent = ba.Agent(driver)

    def on_step(log):
        agent.stop()

    result = agent.run([ba.Step("read"), ba.Step("read")], on_step=on_step)
    assert result.stopped == "emergency"
    assert len(result.steps) == 1


def test_a_should_stop_callback_also_stops():
    result = ba.Agent(FakeDriver()).run([ba.Step("read")], should_stop=lambda: True)
    assert result.stopped == "emergency"
    assert result.steps == []


def test_a_payment_click_waits_for_approval_and_never_runs():
    driver = FakeDriver()
    result = ba.Agent(driver).run([ba.Step("click", "#pay-now")])
    assert result.stopped == "needs_approval"
    assert ("click", "#pay-now") not in driver.calls
    assert "موافقتك" in result.line()


def test_arabic_payment_words_are_caught_too():
    assert ba.needs_approval(ba.Step("click", "زرار ادفع")) != ""
    assert ba.needs_approval(ba.Step("click", "احذف الحساب")) != ""


def test_approval_unlocks_only_the_named_action():
    """d14-15: السويتش لوحده مايفتحش البوابة — لازم اسم الفعل في allow_actions."""
    driver = FakeDriver()
    policy = ba.Policy(allow_actions_needing_approval=True, allow_actions=("click",))
    result = ba.Agent(driver, policy=policy).run([ba.Step("click", "#next-step")])
    assert result.ok is True
    assert ("click", "#next-step") in driver.calls


def test_a_pay_button_is_never_unlocked_by_the_policy_switch():
    """d14-15: كلمة خطر = موافقة دايمًا، حتى لو الفعل مسموح بالاسم."""
    driver = FakeDriver()
    policy = ba.Policy(allow_actions_needing_approval=True, allow_actions=("click", "type"))
    result = ba.Agent(driver, policy=policy).run([ba.Step("click", "#pay-now")])
    assert result.ok is False
    assert result.stopped == "needs_approval"


def test_the_switch_without_a_named_action_still_asks_for_approval():
    driver = FakeDriver()
    policy = ba.Policy(allow_actions_needing_approval=True)
    result = ba.Agent(driver, policy=policy).run([ba.Step("click", "#next-step")])
    assert result.stopped == "needs_approval"


def test_reading_and_scrolling_never_need_approval():
    for step in (ba.Step("goto", "https://example.com"), ba.Step("read"),
                 ba.Step("scroll", "800"), ba.Step("screenshot")):
        assert ba.needs_approval(step) == ""


def test_a_blocked_domain_is_refused_before_opening():
    driver = FakeDriver()
    policy = ba.Policy(blocked_domains=("bank.example",))
    result = ba.Agent(driver, policy=policy).run([ba.Step("goto", "https://bank.example/login")])
    assert result.stopped == "blocked"
    assert driver.calls == []


def _public_dns(*_args, **_kwargs):
    return [(2, 1, 6, "", ("93.184.216.34", 0))]


def test_a_failing_step_stops_the_run_with_its_reason():
    driver = FakeDriver(fail_on="click")
    # الضغط محتاج موافقة دلوقتي، فالاختبار بيسمح بيها عشان يوصل للفشل نفسه.
    agent = ba.Agent(driver,
                     policy=ba.Policy(allow_actions_needing_approval=True,
                                      allow_actions=("click",)),
                     resolver=_public_dns)
    result = agent.run([ba.Step("goto", "https://example.com"),
                        ba.Step("click", "#x"), ba.Step("read")])
    assert result.stopped == "failed"
    assert "RuntimeError" in result.reason
    assert len(result.steps) == 2
    assert result.steps[-1].status == "failed"


def test_the_summary_line_is_honest_for_each_ending():
    ok = ba.Agent(FakeDriver()).run([ba.Step("read")])
    assert ok.line().startswith("خلصت")
    blocked = ba.Agent(FakeDriver(), policy=ba.Policy(blocked_domains=("x.com",))).run(
        [ba.Step("goto", "https://x.com")])
    assert "مش مسموح" in blocked.line()


def test_on_step_reports_each_step_as_it_happens():
    seen = []
    ba.Agent(FakeDriver()).run([ba.Step("read"), ba.Step("read")], on_step=seen.append)
    assert [log.index for log in seen] == [1, 2]
    assert all(log.ok for log in seen)


def test_playwright_driver_explains_how_to_install_it():
    try:
        import playwright  # noqa: F401
    except Exception:
        with pytest.raises(RuntimeError) as exc:
            ba.PlaywrightDriver()
        assert "pip install playwright" in str(exc.value)
    else:
        pytest.skip("Playwright متسطّب في البيئة دي")
