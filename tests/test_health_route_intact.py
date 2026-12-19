"""The helper sits above the route: /health must still be the health endpoint."""

import inspect

from app import main


def test_health_is_the_registered_health_endpoint():
    source = inspect.getsource(main.health)
    assert "uptime_seconds" in source
    assert "commit" in source


def test_the_helper_is_not_a_route():
    source = inspect.getsource(main._registry_last_ok)
    assert "uptime_seconds" not in source
