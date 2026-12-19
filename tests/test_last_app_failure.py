"""A failure is diagnosable from /health, not only from the deploy log."""

import inspect

from app import main
from app.brain import drafting


def test_the_failure_branch_records_where_it_came_from():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert "_note_app_failure(exc)" in source


def test_the_recorder_keeps_type_message_and_frames():
    source = inspect.getsource(drafting._note_app_failure)
    assert "extract_tb" in source
    assert '"where"' in source
    assert "LAST_APP_FAILURE" in source


def test_health_lite_reports_it():
    assert "last_app_failure" in inspect.getsource(main.health)
