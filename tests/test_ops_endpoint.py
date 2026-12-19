"""A count nobody can reach is not a surface.

The owner cannot read the deployment log, so the delivery counts have to be
answerable from a URL he or the operator can open.
"""

from __future__ import annotations


def test_the_delivery_counts_are_reachable_at_a_path():
    from app.main import app

    paths = {getattr(route, "path", None) for route in app.routes}

    assert "/ops/delivery" in paths
