"""The rate-limit branch must not shadow the SQL text() helper."""

import inspect

from app.brain import drafting


def test_the_branch_does_not_shadow_the_sql_text_helper():
    """القرار بقى من فحص الحصة، والفرع مابيعرّفش متغير اسمه text ولا message."""
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    branch = source[source.index("except BrainError as exc"):]
    assert "await self._quota_is_gone()" in branch
    assert "text = str(exc" not in branch
    assert "message = str(exc" not in branch
