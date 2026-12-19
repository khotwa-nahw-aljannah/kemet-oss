"""بنود منخفضة: مفتاح مرفوض مايتخبّاش، غش المقارنة، وآخر درس بيقول خلّصت."""
from __future__ import annotations

import pytest

from kemet_ext import router as router_mod, tutor
from kemet_ext.providers import ProviderError


def _router(*names):
    catalog = tuple(router_mod.ProviderInfo(n, ("chat",), True, "https://x") for n in names)
    return router_mod.Router(catalog=catalog)


def test_an_all_rejected_key_is_reported_as_an_auth_problem():
    r = _router("a", "b")

    def work(_info):
        raise ProviderError("auth", "401")

    with pytest.raises(ProviderError) as err:
        r.call("chat", work)
    assert err.value.kind == "auth"
    assert "المفاتيح" in err.value.detail


def test_a_mixed_failure_keeps_the_last_reason():
    r = _router("a", "b")
    kinds = iter([ProviderError("timeout", "بطيء"), ProviderError("unavailable", "واقع")])

    def work(_info):
        raise next(kinds)

    with pytest.raises(ProviderError) as err:
        r.call("chat", work)
    assert err.value.kind == "unavailable"


def test_a_class_that_cheats_the_comparison_is_refused():
    ok, detail = tutor.check_answer(
        "py-01",
        "class Always:\n    def __eq__(self, other):\n        return True\n"
        "def greet(name):\n    return Always()\n",
    )
    assert ok is False and "غش" in detail


def test_a_normal_answer_is_not_flagged_as_cheating():
    ok, _ = tutor.check_answer("py-01", "def greet(name):\n    return f'أهلاً يا {name}'\n")
    assert ok is True


def test_progress_says_finished_instead_of_returning_another_lesson():
    progress = tutor.Progress(passed=[lesson.id for lesson in tutor.LESSONS])
    assert progress.finished is True
    assert progress.next_lesson() is None
    assert "خلّصت" in progress.headline()
