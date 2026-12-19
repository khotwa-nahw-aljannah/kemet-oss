"""الفحص السريع لازم يعدّي كله، ولازم يمسك عطل حقيقي لما يحصل."""
from __future__ import annotations

from kemet_ext import selfcheck


def test_every_check_passes_on_a_working_build():
    checks = selfcheck.run()
    assert checks, "مفيش فحوصات"
    assert all(c.ok for c in checks), [c.line() for c in checks if not c.ok]


def test_main_exits_zero_when_all_pass(capsys):
    assert selfcheck.main() == 0
    printed = capsys.readouterr().out
    total = len(selfcheck.run())
    assert f"{total}/{total}" in printed


def test_main_exits_one_when_something_fails(monkeypatch, capsys):
    bad = [selfcheck.Check("حساب بخطوات", False, "مردّش")]
    monkeypatch.setattr(selfcheck, "run", lambda: bad)
    assert selfcheck.main() == 1
    assert "✘" in capsys.readouterr().out


def test_the_documented_command_runs_and_reports():
    """`python -m kemet_ext.selfcheck` لازم يطبع السطور ويخرج بصفر."""
    import subprocess
    import sys

    proc = subprocess.run([sys.executable, "-m", "kemet_ext.selfcheck"],
                          capture_output=True, text=True, cwd=".")
    assert proc.returncode == 0, proc.stderr
    assert "ناجح" in proc.stdout and "✘" not in proc.stdout


def test_the_new_grading_layer_is_covered_by_the_selfcheck():
    names = " ".join(c.name for c in selfcheck.run())
    for part in ("الرياضيات", "البرهان", "السند", "سلامة التقرير", "المسار", "الاعتراض", "الشبكة"):
        assert part in names
