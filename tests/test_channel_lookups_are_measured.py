import inspect

from app.brain import drafting


def test_the_channel_turn_records_its_lookup_on_its_own_session():
    # تعليق عربي: الاختبار بيأكد إن التسجيل بيحصل على جلسة خاصة بالقياس مش على جلسة الطلب نفسها
    source = inspect.getsource(drafting.BrainService.draft_for_inbound)

    assert "log_lookup" in source
    assert "SessionFactory" in source
    assert "self.session, owner_id, text_body" not in source
    assert "_cache_session" in source


def test_the_app_draft_path_records_its_lookup_too():
    # المسار التاني (مسودة من التطبيق) كان بره القياس برضه، مش القناة بس
    source = inspect.getsource(drafting.BrainService.draft_for_conversation)

    assert "log_lookup" in source
    assert "_cache_session" in source
    assert "self.session, owner_id, last_inbound" not in source


def test_the_app_draft_path_records_its_timing():
    # نفس المسار كان بره /metrics/timing كمان، مش الكاش بس
    source = inspect.getsource(drafting.BrainService.draft_for_conversation)

    assert 'timing.record(self.session, "model_ms"' in source
    assert "model_started" in source


def test_the_channel_path_caps_the_search_block():
    # أكبر جزء في البرومبت كان بيدخل كامل على القناة: مفيش سقف على نتايج البحث
    from app.brain import prompt_budget

    source = inspect.getsource(drafting.BrainService)
    assert "prompt_budget.cap(" in source
    assert "MAX_SEARCH_BLOCK_TOKENS" in source
    assert prompt_budget.MAX_SEARCH_BLOCK_TOKENS == 1200
    long_block = "نتيجة فيها كلام كتير جدا " * 800
    capped = prompt_budget.cap(long_block, prompt_budget.MAX_SEARCH_BLOCK_TOKENS)
    assert len(capped) < len(long_block)
    assert prompt_budget.CUT_MARK in capped


def test_telegram_runs_a_clear_tool_request_through_the_tool_engine():
    # واتساب كان بيشغّل الأدوات على الطلب الواضح، وتيليجرام كان بيخلي الموديل يخمّن
    from app import telegram_webhook

    source = inspect.getsource(telegram_webhook.handle_telegram_message)
    assert "tool_intent.handle(" in source
    assert "if not is_voice:" in source
    assert '"drafted"' in source
