"""ملف التطبيق المرسل لشات صاحبه نفسه مايقعدش في الأوت بوكس مستني موافقة.

١٩ ديسمبر ٢٠٢٦ — مسودة الصورة كانت بتتعمد لوحدها لما تروح لشات صاحبها
(`_auto_approve_own_chat`)، ومسودة ملف التطبيق لأ. يعني الملف كان بيتحجز
ومابيوصلش أبدًا، لأن مفيش حد تاني يعتمد مسودة رايحة لشات أحمد نفسه.
"""

import inspect

from app.brain import drafting


def test_the_channel_build_path_approves_its_own_chat_draft():
    source = inspect.getsource(drafting.BrainService._app_build_for_channel)
    assert "_auto_approve_own_chat(" in source
    assert source.index("_auto_approve_own_chat(") < source.index("return {")


def test_the_app_chat_build_path_approves_its_own_chat_draft():
    source = inspect.getsource(drafting.BrainService._app_build_answer_in_app)
    assert "_auto_approve_own_chat(" in source
    assert source.index("enqueue_built_app(") < source.index("_auto_approve_own_chat(")
def test_the_queued_document_draft_is_the_one_that_gets_approved():
    # مسودة الملف (التوثيق) صف مستقل عن رد النص، وهي اللي بتبقى في الأوت بوكس
    source = inspect.getsource(drafting.BrainService._app_build_for_channel)
    assert "= await app_delivery.enqueue_built_app(" in source
    before = source.split("await app_delivery.enqueue_built_app(")[0]
    name = before.rsplit("=", 1)[-1].strip()
    after = source.split("await app_delivery.enqueue_built_app(")[1]
    assert "_auto_approve_own_chat(" + name in after

def test_the_reply_does_not_promise_a_file_that_was_not_queued():
    # تحقق أن الرد لا يَعِد بملف لم يُسجّل في الطابور

    source = inspect.getsource(drafting.BrainService._app_build_for_channel)
    sentence = "الملف اتحفظ بس مش قادر أبعتلك عليه على تيليجرام دلوقتي، فمفيش ملف مرفق جاي."

    assert source.count(sentence) == 1

    queued_false_index = source.index("queued = False")
    # أول try بعد العلم ده هو اللي بيتكلم عنه، مش أي try قبله في نفس الميثود
    try_index = source.index("try:", queued_false_index)
    assert queued_false_index < try_index

    rollback_index = source.index("await self.session.rollback()")
    if_not_queued_index = source.index("if not queued:")
    assert rollback_index < if_not_queued_index

    sentence_index = source.index(sentence)
    assert sentence_index > if_not_queued_index
