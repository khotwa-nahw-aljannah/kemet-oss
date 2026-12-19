"""بوابة الجواب: جملة مجاورة مالهاش علاقة بالسؤال مايطلعش عليها وسم تحقق."""
from app.brain.answer_gate import gate


def test_the_moon_sentence_is_rejected_for_a_superlative_question():
    ok, why = gate("إيه أكبر كوكب في المجموعة الشمسية؟",
                   "اثنين من هذه الأقمار أكبر حجماً من الكوكب عطارد")
    assert not ok, why


def test_the_planet_answer_passes():
    ok, _ = gate("إيه أكبر كوكب في المجموعة الشمسية؟",
                 "المشتري هو أكبر كوكب في المجموعة الشمسية")
    assert ok


def test_a_japan_paragraph_without_a_currency_is_rejected():
    ok, why = gate("إيه عملة اليابان؟",
                   "اليابان دولة في شرق آسيا، معروفة بشوارتها وثقافتها التقنية القوية.")
    assert not ok, why


def test_a_currency_answer_passes_against_a_source():
    # من غير مصدر بقت رفض (قرار ١٧ ديسمبر ٢٠٢٦): الاسم اللي مش متحقق منه
    # بيتحفظ غلط، زي «الليرة اليابانية».
    ok, _ = gate("إيه عملة اليابان؟", "العملة الرسمية في اليابان هي الين الياباني (JPY).",
                 "الين الياباني هو العملة الرسمية في اليابان.")
    assert ok


def test_a_clean_currency_answer_passes_without_a_source():
    # القرار اتغيّر ١٧ ديسمبر ٢٠٢٦: «الجنيه المصري» إجابة سليمة.
    ok, why = gate("إيه عملة مصر؟", "عملة مصر هي الجنيه المصري (EGP).")
    assert ok is True, why


def test_a_wrong_currency_is_refused_without_a_source():
    ok, why = gate("إيه عملة اليابان؟", "العملة الرسمية في اليابان هي الليرة اليابانية.")
    assert ok is False


def test_a_short_entity_answer_is_not_penalised():
    ok, _ = gate("عاصمة كندا؟", "أوتاوا")
    assert ok


def test_the_asked_subject_must_be_carried_even_when_the_entity_is_present():
    """«اليابان» في السؤال والجواب، وموضوع السؤال «العملة»."""
    ok, why = gate("إيه عملة اليابان؟",
                   "اليابان دولة في شرق آسيا، معروفة بشوارتها وثقافتها التقنية القوية.")
    assert not ok, why


def test_a_refusal_with_arkan_passes_the_gate():
    ok, _ = gate("ما هي أركان الصلاة؟",
                 "أركان الصلاة هي النية وتكبيرة الإحرام والقيام والركوع والسجود.")
    assert ok


def test_a_count_answer_with_a_digit_passes():
    ok, _ = gate("كام عدد قارات العالم؟", "في العالم ٧ قارات.")
    assert ok


def test_a_count_answer_without_a_digit_is_refused():
    ok, why = gate("كام عدد قارات العالم؟", "القارات كتير ومختلفة في الحجم والسكان.")
    assert not ok, why


def test_the_sun_is_not_a_planet():
    """«أكبر جرم… هو الشمس» عدّى قبل كده لأن «النظام الشمسي» طابق «الشمسية»."""
    ok, why = gate("إيه أكبر كوكب في المجموعة الشمسية؟",
                   "يبقى أكبر جرم في النظام الشمسي وأهم هذه الأجرام طبعاً هو الشمس")
    assert not ok, why


def test_a_nisba_ending_is_not_a_different_word():
    from app.brain.answer_gate import same_word

    assert same_word("الياباني", "اليابان")
    assert same_word("المشترى", "المشتري")


def test_a_wrong_currency_inside_a_right_answer_is_refused():
    src = "العملة الرسمية في اليابان هي الين الياباني، ويصدره بنك اليابان."
    ok, why = gate("إيه عملة اليابان؟",
                   "العملة الرسمية في اليابان هي اليَن (Yen)، ورمزها ¥. الليرة اليابانية هي الوحدة",
                   src)
    assert not ok, why


def test_the_right_currency_passes_with_the_source():
    src = "العملة الرسمية في اليابان هي الين الياباني، ويصدره بنك اليابان."
    ok, _ = gate("إيه عملة اليابان؟", "العملة الرسمية في اليابان هي الين الياباني (¥).", src)
    assert ok


def test_a_language_answer_to_a_currency_question_is_refused_without_a_source():
    ok, why = gate("إيه عملة اليابان؟",
                   "اليابانية هي اللغة الرسمية في اليابان، ويتحدثها أكثر من ١٢٥ مليون شخص.")
    assert not ok, why
