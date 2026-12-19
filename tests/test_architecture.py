"""Layer boundaries as a test: a wrong import fails here, not in production."""
import ast
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent / "kemet_ext"

NETWORK = {"requests", "httpx", "aiohttp", "urllib.request", "http.client", "socket",
           "telegram", "telebot", "aiogram", "openai", "anthropic"}
DOMAIN = {"tasks", "tutor", "pedagogy", "memory", "personality", "voice", "honesty",
          "companion_memory", "context_budget", "providers", "mock_backend", "integrations"}


def imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


def modules():
    return {p.stem: p for p in PKG.glob("*.py") if p.stem != "__init__"}


def test_no_domain_module_reaches_for_the_network():
    offenders = {name: sorted(imports_of(p) & NETWORK) for name, p in modules().items()
                 if name in DOMAIN and imports_of(p) & NETWORK}
    assert offenders == {}


def test_the_channel_guard_does_not_touch_memory_or_the_tutor():
    got = imports_of(PKG / "webhook_guard.py")
    assert not (got & {"companion_memory", "memory", "tutor", "pedagogy"})


def test_the_memory_layers_do_not_import_the_voice_or_the_model():
    got = imports_of(PKG / "companion_memory.py")
    assert not (got & {"voice", "honesty", "providers", "personality"})


def test_every_domain_module_is_importable_standalone():
    import importlib
    for name in sorted(DOMAIN):
        importlib.import_module(f"kemet_ext.{name}")
