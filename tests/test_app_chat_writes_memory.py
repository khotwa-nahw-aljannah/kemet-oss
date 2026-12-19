"""What he says in the app chat is remembered like any other channel.

١٩ ديسمبر ٢٠٢٦: مسار شات التطبيق ماكانش بيكتب ذاكرة خالص. قال «المدرسة اسمها
النيل» ولسه سايلها في محادثة تانية، والرد كان «مفيش عندي حاجة محفوظة».
"""

import inspect

from app.brain import drafting


def test_the_app_turn_remembers_what_he_said():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert "await self._remember_turn(" in source


def test_the_memory_write_happens_before_the_model_call():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert source.index("await self._remember_turn(") < source.index("reply = await self._ask(")


def test_the_write_uses_the_app_channel_and_the_turn_id():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    block = source[source.index("await self._remember_turn("):]
    block = block[:block.index(")") + 1]
    assert 'provider="app"' in block
    assert "turn_id=turn_id" in block
