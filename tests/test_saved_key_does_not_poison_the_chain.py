"""A refused saved key must not take the whole turn's later calls with it.

١٩ ديسمبر ٢٠٢٦: `client()` بيحفظ العميل في `self._client`، و`_complete`
بيرجّعه على طول لو موجود. أول محاولة بمفتاح groq المحفوظ (RPD خلص) كانت
بتخلي محاولة الإصلاح بعدها تروح لنفس المفتاح من غير سلسلة، فالتيرن كله
يرد «حصلت مشكلة عندي».
"""

import inspect

from app.brain import drafting


def test_the_settings_branch_does_not_use_the_cached_client():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "self._settings_client().complete(messages)" in source
    assert "self.client().complete(messages)" not in source


def test_the_settings_client_is_built_fresh():
    source = inspect.getsource(drafting.BrainService._settings_client)
    assert "self._client =" not in source
    assert "OpenAIChatClient(" in source
