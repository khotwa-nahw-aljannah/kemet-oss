"""The digest pin is enforced by the runner, not only by a test.

The pin lived in the test tree and only a test read it, so the boot path
never looked: an edited migration reached production that way at 19:56.
"""

import asyncio
import json

from scripts import apply_migrations


def test_every_migration_matches_its_pin():
    assert apply_migrations.verify_pinned(apply_migrations.plan()) == []


def test_the_runner_stops_before_applying_when_a_pin_is_wrong(tmp_path, monkeypatch):
    pinned = json.loads(apply_migrations.DIGESTS_FILE.read_text(encoding="utf-8"))
    name = sorted(pinned)[0]
    pinned[name] = "0" * 64

    tampered = tmp_path / "migration_digests.json"
    tampered.write_text(json.dumps(pinned), encoding="utf-8")
    monkeypatch.setattr(apply_migrations, "DIGESTS_FILE", tampered)

    code = asyncio.run(apply_migrations.apply("postgresql://unused/unused", True))

    assert code == 1


def test_the_runner_stops_when_a_migration_is_not_pinned(tmp_path, monkeypatch):
    pinned = json.loads(apply_migrations.DIGESTS_FILE.read_text(encoding="utf-8"))
    pinned.pop(sorted(pinned)[0])

    incomplete = tmp_path / "migration_digests.json"
    incomplete.write_text(json.dumps(pinned), encoding="utf-8")
    monkeypatch.setattr(apply_migrations, "DIGESTS_FILE", incomplete)

    code = asyncio.run(apply_migrations.apply("postgresql://unused/unused", True))

    assert code == 1


def test_the_runner_stops_when_the_pin_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(
        apply_migrations, "DIGESTS_FILE", tmp_path / "not-there.json"
    )

    code = asyncio.run(apply_migrations.apply("postgresql://unused/unused", True))

    assert code == 1
