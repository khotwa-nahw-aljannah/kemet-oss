"""A provider that cannot be built is skipped, not raised at the user."""

from types import SimpleNamespace

from app import model_registry
from app.brain.drafting import BrainService


class _Client:
    def __init__(self, key):
        self.key = key


def test_client_falls_through_to_the_next_provider(monkeypatch):
    good = SimpleNamespace(key="good")
    bad = SimpleNamespace(key="cloudflare")
    built = []

    def fake_build(entry, credential="prod"):
        built.append(entry.key)
        if entry.key == "bad":
            raise model_registry.ProviderNotConfigured("no account id")
        return _Client(entry.key)

    monkeypatch.setattr(
        model_registry, "usable",
        lambda: [SimpleNamespace(key="bad"), good],
    )
    monkeypatch.setattr(model_registry, "build", fake_build)
    service = BrainService.__new__(BrainService)
    service._client = None
    service.settings = {}
    monkeypatch.setattr(
        "app.brain.drafting._setting", lambda settings, name, default=None: "",
    )
    client = service.client()
    assert client.key == "good"
    assert built == ["bad", "good"]
