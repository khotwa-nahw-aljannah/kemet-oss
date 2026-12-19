from kemet_ext import source_integrity as S


def test_a_book_claim_without_a_copy_is_hidden():
    out = S.unknown_book_claim("الشافعي", "الأم")
    assert out["show_reference"] is False


def test_a_book_claim_with_full_data_is_shown():
    out = S.unknown_book_claim("الشافعي", "الأم", "طبعة دار المعرفة")
    assert out["show_reference"] is True


def test_an_unknown_quote_is_called_unestablished_not_false():
    out = S.famous_quote_record("عبارة متداولة", origin_found=False)
    assert out["status"] == "غير ثابتة لدي" and out["declare_false"] is False


def test_a_quote_with_a_found_origin_stands():
    assert S.famous_quote_record("عبارة", origin_found=True)["origin_found"] is True


def test_a_quote_record_needs_text():
    assert S.famous_quote_record("", origin_found=False)["ok"] is False


def test_calling_a_quote_fabricated_needs_a_critical_source():
    assert S.forgery_class("موضوع", "")["ok"] is False


def test_a_fabricated_quote_with_its_critical_source_passes():
    out = S.forgery_class("موضوع", "الفوائد المجموعة")
    assert out["kind"] == "موضوع" and out["critical_source"] == "الفوائد المجموعة"


def test_a_misattributed_quote_is_its_own_class():
    assert S.forgery_class("منسوب خطأ")["kind"] == "منسوب خطأ"


def test_an_unknown_forgery_class_is_refused():
    assert S.forgery_class("مكذوب")["ok"] is False


def test_fame_is_not_proof_for_a_companion_saying():
    out = S.companion_attribution("قول متداول", verified=False)
    assert out["fame_is_proof"] is False and out["verified"] is False


def test_a_verified_companion_saying_is_recorded():
    assert S.companion_attribution("أثر", verified=True)["verified"] is True


def test_an_imam_quote_without_a_reference_is_unverified():
    out = S.imam_quote("العلم نور")
    assert out["status"] == "نسبة غير متحققة" and out["verified"] is False


def test_an_imam_quote_with_a_reference_is_verified():
    out = S.imam_quote("العلم نور", "الرسالة ص ٢٠")
    assert out["verified"] is True


def test_a_proverb_is_not_a_verse():
    out = S.quran_verse_check("اتق شر الحليم إذا غضب", matched=False)
    assert out["is_verse"] is False and out["absolute_denial"] is False


def test_a_matched_verse_is_a_verse():
    assert S.quran_verse_check("قل هو الله أحد", matched=True)["is_verse"] is True


def test_a_dua_without_a_hadith_source_stays_general():
    out = S.dua_attribution("اللهم عافني")
    assert out["kind"] == "دعاء عام" and out["prophetic_claim"] is False


def test_a_dua_with_a_hadith_source_is_prophetic():
    out = S.dua_attribution("اللهم عافني", "رواه الترمذي ٣٥٤٧")
    assert out["prophetic_claim"] is True


def test_an_unverified_story_is_labelled_as_circulating():
    out = S.preaching_story("قصة", source_found=False)
    assert out["verified"] is False and "غير متحققة" in out["label"]


def test_a_sourced_story_is_verified():
    assert S.preaching_story("قصة", source_found=True)["verified"] is True


def test_a_composite_quote_from_different_sources_is_refused():
    out = S.composite_quote(["جملة أولى", "جملة ثانية"], single_source=False)
    assert out["ok"] is False


def test_a_quote_from_one_source_keeps_its_quote_marks():
    out = S.composite_quote(["جملة أولى", "جملة ثانية"], single_source=True)
    assert out["quote_marks"] is True


def test_a_composite_needs_two_parts():
    assert S.composite_quote(["جملة"], single_source=True)["ok"] is False


def test_an_authorless_text_does_not_take_a_famous_name():
    out = S.authorless_text("حكمة متداولة")
    assert out["attribution"] == "قائلها غير محدد"


def test_an_authorless_check_needs_text():
    assert S.authorless_text("")["ok"] is False


def test_an_unsourced_proverb_stays_a_proverb():
    out = S.proverb_check("الصبر مفتاح الفرج", hadith_found=False)
    assert out["kind"] == "مثل أو عبارة متداولة" and out["prophetic_claim"] is False


def test_a_sourced_proverb_becomes_a_hadith():
    assert S.proverb_check("نص", hadith_found=True)["kind"] == "حديث"


def test_an_undetermined_book_attribution_is_recorded_as_such():
    out = S.book_authority("كتاب", "مؤلف", index_match=False, undetermined=True)
    assert out["determined"] is False and out["note"] == "النسبة غير محسومة"


def test_a_matched_book_attribution_is_determined():
    out = S.book_authority("كتاب", "مؤلف", index_match=True)
    assert out["determined"] is True and out["note"] is None


def test_a_book_needs_its_title():
    assert S.book_authority("", "مؤلف", index_match=True)["ok"] is False


def test_a_changed_word_in_a_quote_is_located():
    out = S.altered_quote("العلم نور والجهل ظلام", "العلم نور والجهل عار")
    assert out["identical"] is False and out["differences"][0]["quoted"] == "ظلام"


def test_an_identical_quote_has_no_differences():
    out = S.altered_quote("العلم نور", "العلم نور")
    assert out["identical"] is True and out["differences"] == []


def test_significance_is_left_to_context():
    out = S.altered_quote("أ ب", "أ ج")
    assert out["judge_significance"] is False


def test_a_commentary_layer_is_attributed_to_its_owner():
    out = S.commentary_layer("شرح", "النووي")
    assert out["layer"] == "شرح" and out["owner"] == "النووي"


def test_an_unknown_layer_is_refused():
    assert S.commentary_layer("تعليق", "النووي")["ok"] is False


def test_a_layer_needs_its_owner():
    assert S.commentary_layer("متن", "")["ok"] is False
