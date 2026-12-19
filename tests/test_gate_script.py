"""The gate runner has to stay in the repository.

The two-database gate used to live only in the machine that ran it, so a sandbox
restart lost it and the next run rebuilt it from memory. It also has to reset
both test databases: an old database keeps the shape it was first built with and
the drift surfaces as an unrelated test failing inside a half.
"""

import pathlib
import subprocess

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "gate.sh"


def test_the_gate_runner_is_in_the_repository_and_runs_both_halves():
    assert SCRIPT.is_file(), "scripts/gate.sh is missing"
    text = SCRIPT.read_text(encoding="utf-8")

    assert "halfA" in text and "halfB" in text, "the gate must split the suite"
    assert text.count("reset_database ") >= 2, (
        "both test databases must be reset before the run"
    )
    assert "kemet_a_test" in text and "kemet_b_test" in text


def test_the_gate_runner_parses():
    result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_gate_logs_land_somewhere_that_survives_a_restart():
    """The gate log is evidence a batch ships with, so it cannot live in /tmp.

    A sandbox restart wiped the log once and the gate had to be re-run for it.
    """

    text = SCRIPT.read_text(encoding="utf-8")
    assert "OUT=${OUT:-/downloads" in text, (
        "the gate log default must be a path that survives a restart"
    )
    assert 'mkdir -p "$OUT"' in text, "the log directory must be created"
