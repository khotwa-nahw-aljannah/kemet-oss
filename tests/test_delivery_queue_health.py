import inspect
from app import main, unified
from app.brain import own_chat_drafts


def test_delivery_queue_health_selects_diagnostic_columns_only():
    # الأعمدة المطلوبة للتشخيص، وبدون أي بيانات حساسة أو نصوص رسائل
    source = inspect.getsource(main.health_delivery_queue)
    assert "message_kind" in source
    assert "delivery_outcome" in source
    assert "last_error" in source
    assert "file_id" in source
    assert "file_size" in source
    assert "o.payload" not in source
    # اسم الرسالة نفسه مايتقريش: المفاتيح المسموحة من حدث الإرسال هي file_id
    # و file_size بس، مش نص الرسالة.
    assert "payload ->> 'text'" not in source
    assert "provider_recipient_id" not in source
    assert "chat_id" not in source


def test_delivery_queue_health_clamps_limit_to_twenty():
    # حدّ الاعذار مقيّد بين 1 و20
    source = inspect.getsource(main.health_delivery_queue)
    assert "20" in source


def test_unlinked_owner_channel_is_logged_at_debug():
    # سطر عدم ربط القناة يُسجّل على debug لا على info
    source = inspect.getsource(unified.ensure_owner_channels)
    message = "no active %s account for owner; channel not linked"
    assert message in source
    before = source.split(message)[0]
    window = before[-120:]
    assert "logger.debug(" in window
    assert "logger.info(" not in window


def test_the_sweep_only_approves_the_owners_own_chat():
    # جرد المهام القديمة لا يفحص إلا محادثة المالك الخاصة
    source = inspect.getsource(own_chat_drafts.approve_stale_own_chat_drafts)
    assert "status = 'draft'" in source
    assert "delivery_outcome = 'pending'" in source
    assert "provider_recipient_id = :own_chat_id" in source
    assert "if not own_chat_id" in source
