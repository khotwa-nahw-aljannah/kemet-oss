"""A mock backend that exercises every documented tool under a real scope check.

Nothing here talks to a network or holds a credential. The point is that each
documented action is actually invoked through the permission gate, so a wrong
scope name or a missing handler fails a test instead of failing in production.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .integrations import GrantRegistry, IntegrationError, MockService

CATALOG = Path(__file__).resolve().parent.parent / "docs" / "TOOLS.csv"


@dataclass(frozen=True)
class ToolSpec:
    n: int
    service: str
    action: str
    access: str
    risk: str
    scope: str
    what: str
    source: str


def load_catalog(path: Path = CATALOG) -> list[ToolSpec]:
    with open(path, encoding="utf-8") as fh:
        return [ToolSpec(n=int(r["n"]), service=r["service"], action=r["action"],
                         access=r["access"], risk=r["risk"], scope=r["scope"],
                         what=r["what"], source=r["source"]) for r in csv.DictReader(fh)]


class GenericMockService(MockService):
    """Answers any catalogued action, not only the hand-written ones."""

    def __init__(self, name: str, registry: GrantRegistry) -> None:
        super().__init__(name, {"messages": ["mock-1"], "profile": {"mock": True}}, registry)

    def call(self, grant_id: str, action: str, *, write: bool = False, payload: dict | None = None):
        grant = self._registry.get(grant_id)
        if grant.service != self.name:
            raise IntegrationError(f"grant is for {grant.service}, not {self.name}")
        if not grant.allows(action, write=write):
            self.calls.append((action, False))
            if write and action in grant.actions and not grant.allow_write:
                raise IntegrationError(
                    f"write grant required for action {action} on {self.name}: "
                    f"the current grant allows reads only")
            raise IntegrationError(
                f"action {action} is outside this grant for {self.name}")
        self.calls.append((action, True))
        return self._respond(action, payload or {})

    @staticmethod
    def _respond(action: str, payload: dict):
        from .tool_shapes import shape_of

        return shape_of(action, payload)


class MockBackend:
    """Serves every catalogued action with a deterministic stand-in response."""

    def __init__(self, registry: GrantRegistry, catalog: list[ToolSpec] | None = None) -> None:
        self.registry = registry
        self.catalog = catalog if catalog is not None else load_catalog()
        self._services = {s: GenericMockService(s, registry) for s in {t.service for t in self.catalog}}
        self.calls: list[tuple[str, str, bool]] = []

    def spec(self, service: str, action: str) -> ToolSpec:
        for tool in self.catalog:
            if tool.service == service and tool.action == action:
                return tool
        raise IntegrationError(f"no catalogued tool {service}.{action}")

    def call(self, grant_id: str, service: str, action: str, payload: dict | None = None):
        tool = self.spec(service, action)
        write = tool.access == "write"
        result = self._services[service].call(grant_id, action, write=write, payload=payload or {})
        self.calls.append((service, action, write))
        return result
