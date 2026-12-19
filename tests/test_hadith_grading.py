from kemet_ext import hadith_grading as H


def test_each_scholar_ruling_is_kept_apart():
    out = H.grading_matrix([{"scholar": "الترمذي", "ruling": "حسن صحيح"},
                            {"scholar": "ابن حجر", "ruling": "ضعيف"}])
    assert out["ok"] is True and out["merged"] is False and out["distinct_rulings"] == 2


def test_a_ruling_keeps_its_book_and_place():
    out = H.grading_matrix([{"scholar": "الذهبي", "ruling": "منكر", "book": "الميزان", "place": "٣/٢٥"}])
    assert out["gradings"][0]["place"] == "٣/٢٥"


def test_a_ruling_without_its_scholar_is_refused():
    assert H.grading_matrix([{"ruling": "صحيح"}])["ok"] is False


def test_no_rulings_at_all_is_refused():
    assert H.grading_matrix([])["ok"] is False


def test_an_isnad_ruling_does_not_become_a_matn_ruling():
    out = H.ruling_scope("إسناد")
    assert out["allow_matn_claim"] is False


def test_a_hadith_ruling_can_speak_about_the_matn():
    assert H.ruling_scope("حديث")["allow_matn_claim"] is True


def test_an_unknown_ruling_scope_is_refused():
    assert H.ruling_scope("متن")["ok"] is False


def test_a_weakness_word_keeps_the_scholars_own_wording():
    out = H.weakness_word("منكر")
    assert out["keeps_original_wording"] is True and out["meaning"]


def test_very_weak_is_not_the_same_as_weak():
    assert H.weakness_word("ضعيف جدًا")["meaning"] != H.weakness_word("ضعيف")["meaning"]


def test_an_unknown_weakness_word_is_refused():
    assert H.weakness_word("مش ولابد")["ok"] is False


def test_a_muallaq_citation_is_not_graded_like_a_musnad():
    out = H.citation_form("معلق")
    assert out["same_grade_as_musnad"] is False


def test_a_musnad_citation_is_flagged_as_such():
    assert H.citation_form("مسند")["same_grade_as_musnad"] is True


def test_an_unknown_citation_form_is_refused():
    assert H.citation_form("مدرج")["ok"] is False


def test_an_undetermined_connection_stays_open():
    out = H.connection_state("")
    assert out["state"] == "غير محسوم" and out["decided"] is False


def test_a_mursal_connection_is_labelled():
    out = H.connection_state("مرسل")
    assert out["state"] == "مرسل" and out["decided"] is True


def test_an_unknown_connection_state_is_refused():
    assert H.connection_state("معلق")["ok"] is False


def test_many_paths_are_counted_but_do_not_prove_authenticity():
    out = H.tariq_count(["طريق الشام", "طريق العراق"])
    assert out["count"] == 2 and out["count_alone_proves_sahih"] is False


def test_no_known_path_is_refused():
    assert H.tariq_count([])["ok"] is False


def test_disagreement_between_scholars_is_visible():
    out = H.grading_disagreement([{"scholar": "أ", "ruling": "صحيح"},
                                  {"scholar": "ب", "ruling": "حسن"}])
    assert out["disagree"] is True and out["show_scholar_name"] is True


def test_agreement_between_scholars_is_not_a_disagreement():
    out = H.grading_disagreement([{"scholar": "أ", "ruling": "صحيح"},
                                  {"scholar": "ب", "ruling": "صحيح"}])
    assert out["disagree"] is False


def test_an_attribution_needs_the_scholars_own_text():
    assert H.verify_attribution("الترمذي", "")["ok"] is False


def test_an_attribution_with_readable_text_stands():
    out = H.verify_attribution("الترمذي", "هذا حديث حسن")
    assert out["attributed"] is True


def test_attribution_needs_a_scholar():
    assert H.verify_attribution("", "نص")["ok"] is False


def test_a_located_ruling_shows_part_and_page():
    out = H.locate_grading("٣", "٢٥", "١٤٥")
    assert out["located"] is True and out["place"]["page"] == "٢٥"


def test_an_unlocated_ruling_says_so():
    out = H.locate_grading()
    assert out["located"] is False and "تعذر تحديد الموضع" in out["text"]


def test_the_two_sahihs_are_distinguished():
    assert H.sahihayn("البخاري فقط")["where"] == "البخاري فقط"


def test_agreement_of_both_sahihs_is_its_own_label():
    out = H.sahihayn("متفق عليه")
    assert out["ok"] is True and out["verified_position_required"] is True


def test_an_unknown_takhrij_label_is_refused():
    assert H.sahihayn("صحيح لغيره")["ok"] is False


def test_a_sunan_narration_records_book_and_number():
    out = H.sunan_record("سنن أبي داود", "الطهارة", "١٢٣")
    assert out["number"] == "١٢٣" and out["ruling"] is None


def test_a_sunan_ruling_is_attributed_to_its_owner():
    out = H.sunan_record("سنن الترمذي", "الطهارة", "١٢٣", "حسن صحيح")
    assert out["ruling_source"] == "صاحب المصنف أو المحقق"


def test_a_sunan_record_needs_its_number():
    assert H.sunan_record("سنن أبي داود", "الطهارة", "")["ok"] is False


def test_a_companion_saying_is_not_worded_as_prophetic():
    out = H.attribution_kind("موقوف")
    assert out["may_word_as_prophetic"] is False


def test_a_raised_narration_may_be_worded_as_prophetic():
    assert H.attribution_kind("مرفوع")["may_word_as_prophetic"] is True


def test_an_unknown_attribution_kind_is_refused():
    assert H.attribution_kind("مرسل")["ok"] is False


def test_an_inserted_commentary_is_pulled_out_of_the_matn():
    out = H.detect_idraj("قال ﷺ إنما الأعمال بالنيات قال الراوي يعني النية", "قال الراوي يعني النية")
    assert out["separated"] is True and "الراوي" not in out["matn"]


def test_inserted_text_must_exist_in_the_matn():
    assert H.detect_idraj("متن قصير", "كلام ليس فيه")["ok"] is False


def test_a_qudsi_hadith_needs_a_verified_source():
    assert H.qudsi_classify("قدسي", False)["ok"] is False


def test_a_verified_qudsi_hadith_is_its_own_class():
    out = H.qudsi_classify("قدسي", True)
    assert out["separate_class"] is True and out["kind"] == "قدسي"


def test_an_unknown_text_kind_is_refused():
    assert H.qudsi_classify("ملحمي", True)["ok"] is False


def test_each_meaning_based_form_names_its_source():
    out = H.meaning_narration([{"text": "صيغة أولى", "source": "البخاري"}])
    assert out["literal_claim"] is False and out["forms"][0]["source"] == "البخاري"


def test_a_form_without_its_source_is_refused():
    assert H.meaning_narration([{"text": "صيغة"}])["ok"] is False


def test_a_matn_matching_a_recorded_narration_passes():
    out = H.detect_matn_mix("إنما الأعمال بالنيات", ["إنما الأعمال بالنيات"])
    assert out["matches_recorded"] is True and out["mixed_without_notice"] is False


def test_a_composed_matn_is_flagged():
    out = H.detect_matn_mix("إنما الأعمال بالنية الصادقة", ["إنما الأعمال بالنيات"])
    assert out["mixed_without_notice"] is True


def test_mixing_needs_recorded_narrations():
    assert H.detect_matn_mix("متن", [])["ok"] is False


def test_a_ziyada_is_stored_as_its_own_part():
    out = H.ziyada_record("وزاد: وارفع يديك", "طريق الشام", "ثابتة")
    assert out["independent_part"] is True and out["ruling"] == "ثابتة"


def test_a_ziyada_needs_its_path():
    assert H.ziyada_record("زيادة", "")["ok"] is False
