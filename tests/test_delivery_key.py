"""
The delivery key has to be the same in every process.

Python's hash() for a string is randomised per process, so a key built from
it changes on every restart and the same follow-up becomes a second message
instead of the one already in the chat. These tests hold the key stable.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

QUESTION = "بكام اشتراك يوتيوب بريميوم في مصر؟"


def _key_with_seed(seed: int) -> str:
    env = dict(os.environ, PYTHONHASHSEED=str(seed))
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "from app.brain.drafting import _question_key; "
            f"print(_question_key({QUESTION!r}))",
        ],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stderr[-800:]
    return completed.stdout.strip()


def test_the_same_question_gets_the_same_key_in_another_process():
    first = _key_with_seed(0)
    second = _key_with_seed(1)

    assert first, "the key came back empty"
    assert first == second, (
        "the delivery key changed with the process hash seed: "
        f"{first} != {second}"
    )


def test_no_delivery_key_is_built_from_the_process_hash():
    source = (PROJECT_ROOT / "app" / "brain" / "drafting.py").read_text(
        encoding="utf-8"
    )

    assert "abs(hash(" not in source
