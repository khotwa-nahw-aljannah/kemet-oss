"""The failure recorder itself must not raise: a NameError there hides the bug."""

from app.brain import drafting


def test_recording_a_failure_does_not_raise():
    try:
        raise RuntimeError("the original cause")
    except RuntimeError as exc:
        drafting._note_app_failure(exc)
    assert drafting.LAST_APP_FAILURE["type"] == "RuntimeError"
    assert drafting.LAST_APP_FAILURE["message"].startswith("the original")
    assert isinstance(drafting.LAST_APP_FAILURE["at"], float)
    assert drafting.LAST_APP_FAILURE["where"]
