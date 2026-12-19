"""التحكم المحلي: سقف خطوات، إيقاف فوري، وموافقة على أي خطوة حسّاسة."""
from __future__ import annotations

import os

import pytest

from kemet_ext import desktop as dt


class FakeDriver:
    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on

    def _check(self, name):
        if self.fail_on == name:
            raise RuntimeError("الشاشة مش متاحة")

    def move(self, x, y):
        self._check("move"); self.calls.append(("move", x, y))

    def click(self, x, y):
        self._check("click"); self.calls.append(("click", x, y))

    def type(self, text):
        self._check("type"); self.calls.append(("type", text))

    def key(self, name):
        self._check("key"); self.calls.append(("key", name))

    def scroll(self, dy):
        self.calls.append(("scroll", dy))

    def screenshot(self):
        self.calls.append(("screenshot",))
        return b"PNG"


def test_a_plain_run_records_a_screenshot_per_step():
    driver = FakeDriver()
    result = dt.DesktopAgent(driver).run([dt.Step("move", 10, 20), dt.Step("click", 10, 20)])
    assert result.ok is True
    assert all(step.screenshot == b"PNG" for step in result.steps)
    assert [c[0] for c in driver.calls].count("screenshot") == 2


def test_the_step_cap_stops_the_run():
    result = dt.DesktopAgent(FakeDriver(), policy=dt.Policy(max_steps=2)).run(
        [dt.Step("key", key="a") for _ in range(5)]
    )
    assert result.stopped == "cap"
    assert len([s for s in result.steps if s.ok]) == 2


def test_panic_stops_before_the_next_step():
    agent = dt.DesktopAgent(FakeDriver())
    result = agent.run([dt.Step("key", key="a"), dt.Step("key", key="b")],
                       on_step=lambda log: agent.panic())
    assert result.stopped == "panic"
    assert len(result.steps) == 1


def test_a_payment_step_needs_approval_and_does_not_run():
    driver = FakeDriver()
    step = dt.Step("click", 100, 200, note="اضغط ادفع")
    result = dt.DesktopAgent(driver).run([step])
    assert result.stopped == ""
    assert result.pending_approval
    assert ("click", 100, 200) not in driver.calls
    assert "موافقتك" in result.line()


def test_approval_by_identity_unlocks_that_exact_step():
    driver = FakeDriver()
    step = dt.Step("click", 100, 200, note="اضغط ادفع")
    result = dt.DesktopAgent(driver).run([step], approvals={step.ident})
    assert result.ok is True
    assert ("click", 100, 200) in driver.calls


def test_approval_for_one_step_does_not_cover_another():
    driver = FakeDriver()
    first = dt.Step("click", 1, 1, note="ادفع")
    second = dt.Step("click", 2, 2, note="احذف")
    result = dt.DesktopAgent(driver).run([first, second], approvals={first.ident})
    assert result.pending_approval and "احذف" in result.pending_approval
    assert ("click", 2, 2) not in driver.calls


def test_typing_a_password_is_sensitive():
    assert dt.looks_sensitive(dt.Step("type", text="كلمة السر 123")) is True
    assert dt.looks_sensitive(dt.Step("type", text="مرحبا")) is False


def test_coordinates_outside_the_screen_are_refused():
    result = dt.DesktopAgent(FakeDriver(), policy=dt.Policy(screen_size=(800, 600))).run(
        [dt.Step("click", 5000, 10)]
    )
    assert result.stopped == "failed"
    assert "بره الشاشة" in result.reason


def test_a_driver_failure_is_reported_with_its_name():
    result = dt.DesktopAgent(FakeDriver(fail_on="type")).run([dt.Step("type", text="أهلا")])
    assert result.stopped == "failed"
    assert "RuntimeError" in result.reason


def test_screenshots_are_saved_in_order(tmp_path):
    dt.DesktopAgent(FakeDriver(), out_dir=str(tmp_path)).run(
        [dt.Step("key", key="a"), dt.Step("key", key="b")]
    )
    assert sorted(os.listdir(tmp_path)) == ["desk-01.png", "desk-02.png"]


def test_the_line_is_honest_for_success_and_failure():
    ok = dt.DesktopAgent(FakeDriver()).run([dt.Step("key", key="a")])
    assert ok.line().startswith("خلصت")
    failed = dt.DesktopAgent(FakeDriver(fail_on="key")).run([dt.Step("key", key="a")])
    assert "وقفت عند" in failed.line()


def test_the_pyautogui_driver_explains_what_to_install():
    try:
        import pyautogui  # noqa: F401
        import mss  # noqa: F401
    except Exception:
        with pytest.raises(RuntimeError) as exc:
            dt.PyAutoGUIDriver()
        assert "pip install pyautogui" in str(exc.value)
    else:
        pytest.skip("المكتبات متسطّبة هنا")


# --- الخطة الجاية من السيرفر ---

def test_a_server_plan_becomes_steps():
    steps = dt.plan_from_json([
        {"kind": "click", "x": 100, "y": 200, "note": "افتح البرنامج"},
        {"kind": "type", "text": "أهلا"},
    ])
    assert [s.kind for s in steps] == ["click", "type"]
    assert steps[0].x == 100


def test_an_unknown_step_kind_is_refused():
    with pytest.raises(ValueError):
        dt.plan_from_json([{"kind": "format_disk"}])


def test_a_plan_longer_than_the_cap_is_cut():
    steps = dt.plan_from_json([{"kind": "key", "key": "a"}] * 50, max_steps=5)
    assert len(steps) == 5


def test_bad_coordinates_are_refused_not_guessed():
    with pytest.raises(ValueError):
        dt.plan_from_json([{"kind": "click", "x": "شمال", "y": 1}])


def test_a_plan_that_is_not_a_list_is_refused():
    with pytest.raises(ValueError):
        dt.plan_from_json({"kind": "click"})


def test_sensitive_flag_survives_the_parse():
    steps = dt.plan_from_json([{"kind": "click", "x": 1, "y": 1, "sensitive": True}])
    assert dt.looks_sensitive(steps[0]) is True
