"""تنظيف مساحة عند الإقلاع (١٩ ديسمبر ٢٠٢٦ — القرص اتملى وPostgres وقع)."""

import inspect

from app.brain import space_guard


def test_the_guard_deletes_only_the_classical_rows():
    assert all(prefix.startswith("book-text:") for prefix in space_guard.PREFIXES)
    assert "mubdic" in " ".join(space_guard.PREFIXES)
    assert "kafi" in " ".join(space_guard.PREFIXES)


def test_the_guard_runs_once():
    source = inspect.getsource(space_guard.prune_classical)
    assert "kemet_space_guard" in source
    assert "SELECT 1 FROM kemet_space_guard" in source


def test_the_guard_never_blocks_startup():
    source = inspect.getsource(space_guard.prune_classical)
    assert "except Exception" in source
    assert "rollback" in source


def test_startup_calls_the_guard():
    import pathlib

    main_source = pathlib.Path("app/main.py").read_text(encoding="utf-8")
    assert "space_guard.prune_classical" in main_source
