import pytest

from kemet_ext.integrations import GrantRegistry, IntegrationError
from kemet_ext.mock_backend import MockBackend, load_catalog


def backend():
    registry = GrantRegistry()
    return MockBackend(registry), registry


def test_the_catalog_loads_and_has_unique_tools():
    catalog = load_catalog()
    assert len(catalog) >= 150
    pairs = [(t.service, t.action) for t in catalog]
    assert len(set(pairs)) == len(pairs)


def test_every_catalogued_tool_runs_under_its_own_scope():
    be, registry = backend()
    failures = []
    for tool in be.catalog:
        grant = registry.request(tool.service, [tool.action], allow_write=(tool.access == "write"),
                                 consent_ref="test:107666153", days=1)
        try:
            result = be.call(grant.id, tool.service, tool.action)
        except Exception as exc:  # noqa: BLE001 - reported, not swallowed
            failures.append((tool.scope, repr(exc)))
            continue
        if not isinstance(result, dict) or result.get("mock") is not True:
            failures.append((tool.scope, "no mock response"))
    assert failures == []


def test_a_write_tool_is_refused_by_a_read_grant():
    be, registry = backend()
    write_tool = next(t for t in be.catalog if t.access == "write")
    grant = registry.request(write_tool.service, [write_tool.action], allow_write=False,
                             consent_ref="test:1", days=1)
    with pytest.raises(IntegrationError):
        be.call(grant.id, write_tool.service, write_tool.action)


def test_a_tool_outside_the_grant_is_refused():
    be, registry = backend()
    tool = be.catalog[0]
    other = next(t for t in be.catalog if t.service == tool.service and t.action != tool.action)
    grant = registry.request(tool.service, [tool.action], allow_write=True, consent_ref="test:1", days=1)
    with pytest.raises(IntegrationError):
        be.call(grant.id, tool.service, other.action)


def test_an_uncatalogued_action_is_refused():
    be, registry = backend()
    tool = be.catalog[0]
    grant = registry.request(tool.service, ["made_up_action"], allow_write=True, consent_ref="test:1", days=1)
    with pytest.raises(IntegrationError):
        be.call(grant.id, tool.service, "made_up_action")


def test_a_grant_from_another_service_cannot_call_this_one():
    be, registry = backend()
    a = be.catalog[0]
    b = next(t for t in be.catalog if t.service != a.service)
    grant = registry.request(a.service, [a.action], allow_write=True, consent_ref="test:1", days=1)
    with pytest.raises(IntegrationError):
        be.call(grant.id, b.service, b.action)


def test_the_backend_records_every_call():
    be, registry = backend()
    tool = be.catalog[0]
    grant = registry.request(tool.service, [tool.action], allow_write=True, consent_ref="test:1", days=1)
    be.call(grant.id, tool.service, tool.action)
    assert be.calls == [(tool.service, tool.action, tool.access == "write")]
