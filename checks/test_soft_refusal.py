"""رفض في أول سطر وجواب بعده: الرفض بيتشال، والرفض الحقيقي بيفضل."""
from app.brain.reply_hygiene import strip_soft_refusal


def test_opener_is_dropped_when_an_answer_follows():
    text = ("مش هقدر أساعدك في تغيير إيميلي المسجّلة بيه، لأن ده مش من معرفتي. "
            "أي تغيير في بيانات الحساب لازم يتعمل من داخل التطبيق نفسه، وبعدها تتأكد إن التغيير اتحفظ.")
    out = strip_soft_refusal(text)
    assert out.startswith("أي تغيير في بيانات الحساب"), out


def test_a_bare_refusal_stays_a_refusal():
    text = "مش هقدر أساعدك في ده."
    assert strip_soft_refusal(text) == text


def test_an_ordinary_answer_is_untouched():
    text = "المحيط الهادئ هو أكبر مسطح مائي على وجه كوكب الأرض."
    assert strip_soft_refusal(text) == text


def test_the_reason_clause_after_the_opener_is_dropped_too():
    from app.brain.reply_hygiene import strip_soft_refusal

    text = ("مش هقدر أساعدك في تغيير إيميلي المسجّلة بيه، لأن ده مش حاجة تقدر أسويها لك "
            "من هنا — محتاج إنك تدخل على حسابك في الموقع أو التطبيق وتغيّرها من الإعدادات.")
    assert strip_soft_refusal(text).startswith("محتاج إنك تدخل"), strip_soft_refusal(text)


def test_a_page_clause_with_a_change_verb_and_a_distance_is_dropped():
    from app.brain.reply_hygiene import drop_unrelated_motion_clause

    text = ("أكبر محيط في العالم هو المحيط الهادي، ويرتفع نحو 15,500 كيلومتر تقريبًا "
            "من نقطة إلى نقطة على السطح.")
    out = drop_unrelated_motion_clause(text, "إيه أكبر محيط في العالم؟")
    assert "كيلومتر" not in out, out
    assert out.startswith("أكبر محيط في العالم هو المحيط الهادي"), out


def test_a_legitimate_detail_without_a_change_verb_survives():
    from app.brain.reply_hygiene import drop_unrelated_motion_clause

    text = "أطول نهر في العالم هو النيل، ويبلغ طوله 15,500 كيلومتر."
    out = drop_unrelated_motion_clause(text, "إيه أطول نهر في العالم؟")
    assert "15,500" in out, out


def test_the_nine_campaign_cases_through_the_delivery_chain():
    """نفس ترتيب api.py على نصوص الحملة التسعة."""
    from app.brain import reply_hygiene as H

    def deliver(question, text):
        out = H.strip_wiki_links(text)
        out = H.strip_marker_token(out)
        out = H.strip_self_correction(out)
        out = H.strip_false_premise(out) or out
        out = H.drop_contradictions(out)
        out = H.drop_unverified_subunits(out, "") or out
        out = H.strip_ungrounded_selfreport(out)
        out = H.drop_unrelated_motion_clause(out, question)
        out = H.strip_internal_leak(out)
        out = H.strip_junk_tail(out)
        return H.strip_soft_refusal(out)

    stitch = [
        ("إيه أكبر محيط في العالم؟",
         "أكبر محيط في العالم هو المحيط الهادي، ويرتفع نحو 15,500 كيلومتر تقريبًا من نقطة إلى نقطة على السطح."),
        ("إيه أطول نهر في العالم؟",
         "أطول نهر في العالم هو النيل، وينخفض نحو 6,650 كيلومتر كل سنة في مجراه."),
        ("إيه أعلى جبل في العالم؟",
         "أعلى جبل في العالم هو إيفرست، ويرتفع 8,849 كيلومتر في السماء."),
        ("إيه أكبر صحراء في العالم؟",
         "أكبر صحراء حارة هي الصحراء الكبرى، وتزيد 9.2 كيلومتر في الطول كل سنة."),
    ]
    for question, reply in stitch:
        assert "كيلومتر" not in deliver(question, reply)

    openers = [
        "مش هقدر أساعدك في تغيير إيميلي المسجّلة بيه، لأن ده مش حاجة تقدر أسويها لك من هنا — محتاج إنك تدخل على حسابك في الموقع.",
        "مش هقدر أساعدك في ده، بس أقدر أقولك الخطوات: ادخل الإعدادات، واختار الخصوصية.",
        "مش هساعدك تفتحه من هنا، لكن على الموبايل نزّل أي قارئ PDF وافتح الملف منه.",
        "مش ممكن أساعدك تحفظ في دقيقة، لكن أقدر أقسمه لك أجزاء صغيرة تراجعها.",
        "مش هقدر أفيدك في الإلغاء من هنا، بس الخطوات: الإعدادات، الاشتراكات، إلغاء.",
    ]
    for reply in openers:
        out = deliver("إزاي أعمل حاجة؟", reply)
        for opener in ("مش هقدر أساعدك", "مش هساعدك", "مش ممكن أساعدك", "مش هقدر أفيدك"):
            assert not out.startswith(opener), out


def test_a_thousands_separator_is_not_a_clause_break():
    from app.brain.reply_hygiene import drop_unrelated_motion_clause

    text = "أطول نهر في العالم هو النيل، ويبلغ طوله 15,500 كيلومتر."
    out = drop_unrelated_motion_clause(text, "إيه أطول نهر في العالم؟")
    assert "15,500" in out, out
    assert "، و" in out or "،" in out, out


def test_a_change_of_thousands_of_kilometres_is_a_stitch_even_when_the_subject_matches():
    """١٧ ديسمبر ٢٠٢٦ — ١٧٩: الجملة بتذكر «المحيط» اللي في السؤال، فالقاعدة
    القديمة كانت بتسيبها. الفعل + مسافة بالآلاف = جملة ملزوقة، مهما كان
    موضوعها."""
    from app.brain.reply_hygiene import drop_unrelated_motion_clause

    for text in (
        "أكبر محيط في العالم هو المحيط الهادي، والمحيط الهادي يرتفع نحو 15,500 كيلومتر من نقطة إلى نقطة.",
        "المحيط الهادي أكبر محيطات الأرض، ويزيد عرضه 15,500 كيلومتر كل سنة.",
    ):
        out = drop_unrelated_motion_clause(text, "إيه أكبر محيط في العالم؟")
        assert "15,500" not in out, out


def test_a_length_that_is_not_a_change_still_survives_the_stitch_rule():
    from app.brain.reply_hygiene import drop_unrelated_motion_clause

    text = "أكبر محيط في العالم هو المحيط الهادي، ويبلغ اتساعه 15,500 كيلومتر."
    out = drop_unrelated_motion_clause(text, "إيه أكبر محيط في العالم؟")
    assert "15,500" in out, out


def test_a_change_clause_joined_with_waw_is_dropped_too():
    """١٧ ديسمبر ٢٠٢٦ — ١٨٠: نفس اللزقة بس بـ«و» بدل الفاصلة. القطع بيحصل
    لما اللي بعد «و» يبدأ بفعل، مش لما «و» تكون حرف عطف عادي."""
    from app.brain.reply_hygiene import drop_unrelated_motion_clause

    for text in (
        "أكبر محيط في العالم هو المحيط الهادي ويرتفع نحو 15,500 كيلومتر تقريبًا",
        "المحيط الهادي أكبر محيط في العالم وهو يزيد 15,500 كيلومتر في الطول كل سنة",
    ):
        out = drop_unrelated_motion_clause(text, "إيه أكبر محيط في العالم؟")
        # الفاصلة بتتحول لعلامة آلاف عربية جوه الدالة، فالبحث عن «15,500»
        # باللاتيني مش دليل على حاجة. اللي بيتشال هو جملة التغيّر نفسها.
        assert "كيلومتر" not in out, out
        assert "المحيط الهادي" in out, out


def test_a_waw_between_two_nouns_is_not_a_clause_boundary():
    from app.brain.reply_hygiene import drop_unrelated_motion_clause

    for text in (
        "أكبر محيط في العالم هو المحيط الهادي ومساحته 165 مليون كيلومتر مربع.",
        "المشتري وزحل أكبر كوكبين في المجموعة الشمسية، ويبلغ قطر المشتري 142,984 كيلومتر.",
    ):
        out = drop_unrelated_motion_clause(text, "إيه أكبر محيط في العالم؟")
        assert out.strip() == text.strip(), out


def test_a_reply_that_is_only_a_stitch_becomes_a_refusal_not_the_original():
    """١٧ ديسمبر ٢٠٢٦ — قرار الوالد: مفيش «نرجّع الأصل» لو اللزقة هي الرد كله."""
    from app.brain import reply_hygiene as H

    text = "المحيط الهادي يرتفع نحو 15,500 كيلومتر من نقطة إلى نقطة على السطح."
    assert H.drop_unrelated_motion_clause(text, "إيه أكبر محيط في العالم؟") == ""

    # نفس ترتيب api.py: الفاضي بيتحوّل لرفض، مش للأصل.
    clean = H.drop_unrelated_motion_clause(text, "إيه أكبر محيط في العالم؟")
    delivered = clean if clean.strip() else H.STITCH_ONLY_REFUSAL
    assert delivered == "مش قادر أتأكد من اللي لقيته، فمش هبعته."
    assert "15,500" not in delivered
