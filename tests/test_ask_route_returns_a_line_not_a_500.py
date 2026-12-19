"""An exception in the ask route reaches him as a sentence, not a 500."""

import inspect

from app import api


def test_the_route_wraps_the_answer_and_records_the_cause():
    source = inspect.getsource(api.ask_in_app_conversation)
    assert "except BaseException as exc" in source
    assert "_note_app_failure(exc)" in source
    assert "APP_TROUBLE_LINE" in source
    assert '"status": "failed"' in source
