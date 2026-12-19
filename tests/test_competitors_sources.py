"""Every competitor claim carries two sources, and Muse/Hermes say if it costs.

The rule from the request list: two sources per feature before a fact is
written down, and a free alternative named before anything paid.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kemet_ext import competitors


def test_muse_and_hermes_have_a_second_source():
    for name in ("Muse", "Hermes"):
        target = competitors.by_name(name)
        assert target.source_url.startswith("https://"), name
        assert target.extra_sources, f"{name} has no second source"
        assert all(url.startswith("https://") for url in target.extra_sources)


def test_the_two_researched_entries_state_whether_they_cost():
    for name in ("Muse", "Hermes"):
        target = competitors.by_name(name)
        assert target.free_api is not None, name
        assert "فلوس" in target.note or "مجاني" in target.note, name


def test_hermes_is_free_to_run_and_muse_api_is_paid():
    assert competitors.by_name("Hermes").free_product is True
    assert competitors.by_name("Muse").free_api is False


def test_the_gap_list_still_reads_the_same_shape():
    gaps = competitors.gaps()

    assert isinstance(gaps, dict)
    for name, missing in gaps.items():
        assert isinstance(name, str)
        assert isinstance(missing, list)
