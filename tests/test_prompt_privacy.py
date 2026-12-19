"""الاسم يمشي والحقيقة تفضل — قبل أي مزوّد بيتدرّب على الداتا.

١٧ ديسمبر ٢٠٢٦: `server_privacy.redact` بيشيل أرقام وإيميلات بس، فـ«أخويا
اسمه محمد، في ٣ ثانوي» كانت بتوصل زي ما هي. ده مش تنقية، ده مرور.
"""

from app.brain import prompt_privacy


def test_a_name_after_ismuhu_is_replaced_and_the_fact_survives():
    block = "أخويا اسمه محمد، في ٣ ثانوي"
    out = prompt_privacy.redact_block(block)
    assert "محمد" not in out
    assert prompt_privacy.PLACEHOLDER in out
    assert "٣ ثانوي" in out, "المعلومة النافعة لازم تفضل"
    assert not prompt_privacy.leaks(out)


def test_a_relation_line_loses_the_name_and_keeps_the_relation():
    block = "محمد — أخوك\nفاطمة — أختك في ٢ ثانوي"
    out = prompt_privacy.redact_block(block)
    assert "محمد" not in out and "فاطمة" not in out
    assert "أخوك" in out and "٢ ثانوي" in out


def test_the_same_name_elsewhere_in_the_block_is_also_removed():
    block = "محمد — أخوك\nمحمد بياخد درس رياضة السبت"
    out = prompt_privacy.redact_block(block)
    assert "محمد" not in out
    assert "درس رياضة السبت" in out


def test_a_students_own_words_are_dropped():
    block = "من كلامك: «أنا محمد وبذاكر بالليل»\nبيذاكر بالليل"
    out = prompt_privacy.redact_block(block)
    assert "من كلامك" not in out
    assert "محمد" not in out
    assert "بيذاكر بالليل" in out


def test_a_block_with_no_names_is_unchanged():
    block = "الطالب ضعيف في النحو، وغلط في المبتدأ والخبر"
    assert prompt_privacy.redact_block(block) == block
    assert not prompt_privacy.leaks(block)


def test_a_name_that_survives_is_reported_as_a_leak():
    """الاتجاه التاني: لو الاسم فضل، `leaks` لازم تقول كده — مش تعدّيه."""
    assert prompt_privacy.leaks("أخويا اسمه محمد")
    assert not prompt_privacy.leaks("أخويا اسمه [اسم]")


def test_the_existing_redactor_still_runs_on_top():
    from kemet_ext import server_privacy

    assert server_privacy.redact("رقمي 01012345678") == "رقمي [رقم]"


def test_the_old_redactor_alone_leaves_the_name_in_place():
    """الفجوة اللي اتقفلت: التنقية القديمة بتشيل الأرقام بس، والاسم بيعدي.

    لو ده بقى False يوم، يبقى حد غيّر `redact` وأضاف تنقية أسماء — ساعتها
    التست ده يتشال لأنه بقى بيوصف حاجة مش موجودة، مش يتظبّط.
    """
    from kemet_ext import server_privacy

    survived = server_privacy.redact("أخويا اسمه محمد، في ٣ ثانوي")
    assert "محمد" in survived
    assert "محمد" not in prompt_privacy.redact_block(survived)


def test_a_training_provider_never_sees_the_name_or_the_relations():
    """تست ١١ من المواصفات: المزوّد المتدرّب مايشوفش اسم ولا اقتباس."""
    messages = [
        {"role": "system", "text": "أنت كيميت.\nصاحبك اسمه أحمد، والمسودات دي بتتبعت باسمه.\n"},
        {"role": "user", "text": "أخويا اسمه محمد، في ٣ ثانوي\n\nمن كلامك: «أنا أحمد»\n\nاشرح الميتوزي"},
    ]
    sent = prompt_privacy.for_provider(messages, "train")
    blob = " ".join(str(m.get("text") or "") for m in sent)
    assert "أحمد" not in blob
    assert "محمد" not in blob
    assert "من كلامك" not in blob
    assert "اشرح الميتوزي" in blob, "سؤال الطالب لازم يفضل"


def test_a_no_train_provider_still_carries_the_name_and_the_relations():
    """تست ١٢: التنقية قرار توجيه، مش شيل عام بيضيّع استمرارية الطالب."""
    messages = [
        {"role": "system", "text": "صاحبك اسمه أحمد، والمسودات دي بتتبعت باسمه.\n"},
        {"role": "user", "text": "أخويا اسمه محمد، في ٣ ثانوي"},
    ]
    sent = prompt_privacy.for_provider(messages, "no_train")
    blob = " ".join(str(m.get("text") or "") for m in sent)
    assert "أحمد" in blob and "محمد" in blob


def test_a_name_that_survives_blocks_the_send_entirely():
    """تست ١٤: اسم معروف لسه ظاهر بعد التنقية = مفيش إرسال لمزوّد متدرّب.

    الاسم اللي ملهوش موضع («اسمه/الاسم —») ماينفعش التنقية تخمّنه، ولهذا
    بنمرّر الأسماء اللي إحنا متأكدين منها. لو واحد منها لسه في النص، السؤال
    مايخرجش.
    """
    messages = [{"role": "user", "text": "محمد بياخد درس رياضة السبت"}]
    assert prompt_privacy.for_provider(
        messages, "train", known_names=("محمد",)) is None
    # من غير ما نعرفه، الرسالة بتعدي منقّاة زي ما هي
    assert prompt_privacy.for_provider(messages, "train") is not None


def test_provider_classes_follow_the_spec():
    assert prompt_privacy.provider_class("cloudflare") == "no_train"
    assert prompt_privacy.provider_class("groq") == "no_train"
    assert prompt_privacy.provider_class("gemini") == "train"
    assert prompt_privacy.provider_class("kilo") == "open"
    assert prompt_privacy.provider_class("horde") == "open"
    assert prompt_privacy.provider_class("something-new") == "train"
