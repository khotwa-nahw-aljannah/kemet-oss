"""The running code must be identifiable from outside.

The commit proves a deploy happened, not what the archive contained: a stale
archive was pushed twice and the commit looked fine both times. /health now
reports a hash of the source that is actually running, so one live request
proves which code is deployed.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import build_stamp  # noqa: E402


def test_the_hash_is_twelve_hex_characters():
    value = build_stamp.code_hash()
    assert len(value) == 12
    int(value, 16)


def test_the_hash_is_stable_within_a_process():
    assert build_stamp.code_hash() == build_stamp.code_hash()


def test_a_changed_source_file_changes_the_hash(tmp_path):
    source = tmp_path / "sample.py"
    source.write_text("x = 1\n", encoding="utf-8")
    before = build_stamp.code_hash(root=tmp_path)
    source.write_text("x = 2\n", encoding="utf-8")
    assert build_stamp.code_hash(root=tmp_path) != before


def test_a_renamed_file_changes_the_hash(tmp_path):
    (tmp_path / "one.py").write_text("x = 1\n", encoding="utf-8")
    before = build_stamp.code_hash(root=tmp_path)
    (tmp_path / "one.py").rename(tmp_path / "two.py")
    assert build_stamp.code_hash(root=tmp_path) != before


def test_health_reports_the_code_hash():
    from fastapi.testclient import TestClient

    from app.main import app

    # No context manager: the lifespan opens a real database connection,
    # and this test is about the payload, not about startup.
    client = TestClient(app)
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["code"] == build_stamp.code_hash()
