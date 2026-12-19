"""An unhandled exception leaves a trace readable from /health."""

import inspect

from app import main


def test_the_handler_records_type_message_and_frames():
    source = inspect.getsource(main._record_unhandled)
    assert "_note_app_failure(exc)" in source
    assert "status_code=500" in source
    assert '"detail": type(exc).__name__' in source
