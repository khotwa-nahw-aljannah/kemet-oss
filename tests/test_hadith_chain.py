from kemet_ext import hadith_chain as C


def test_the_narrator_name_is_shown_as_reported_and_as_standard():
    out = C.narrator_identity("أبو هريرة", "عبد الرحمن بن صخر")
    assert out["show_both"] is True and out["same"] is False


def test_an_identical_narrator_name_is_flagged_as_the_same():
    assert C.narrator_identity("أبو هريرة", "أبو هريرة")["same"] is True


def test_a_narrator_needs_both_forms():
    assert C.narrator_identity("أبو هريرة", "")["ok"] is False


def test_the_kind_of_unknownness_is_named():
    out = C.jahala_type("مجهول الحال", "ابن حجر", "مستور", "التقريب")
    assert out["kind"] == "مجهول الحال" and out["place"] == "التقريب"


def test_unknownness_needs_the_critics_own_phrase():
    assert C.jahala_type("مجهول العين", "ابن حجر", "")["ok"] is False


def test_an_unknown_kind_of_unknownness_is_refused():
    assert C.jahala_type("مجهول تمامًا", "ناقد", "عبارة")["ok"] is False


def test_narrator_dates_are_recorded():
    out = C.narrator_dates("٥٨", "١٠٤")
    assert out["birth"] == "٥٨" and out["death"] == "١٠٤"


def test_a_time_conflict_is_a_clue_not_an_automatic_verdict():
    out = C.narrator_dates("١٢٠", "١٠٥", conflict=True)
    assert out["auto_verdict"] is False and "قرينة" in out["note"] or "مراجعة" in out["note"]


def test_an_ikhtilat_note_does_not_judge_a_single_narration():
    out = C.ikhtilat_note("اختلط في آخر عمره", "٢٠٠")
    assert out["no_single_hadith_verdict"] is True


def test_an_ikhtilat_note_needs_its_text():
    assert C.ikhtilat_note("")["ok"] is False


def test_tadlis_is_recorded_with_its_source():
    out = C.tadlis_field("يدلس تدليس تسوية", "طبقات المدلسين", "عن فلان")
    assert out["source"] == "طبقات المدلسين" and out["anana"] is True


def test_explicit_hearing_is_detected():
    out = C.tadlis_field("ثقة", "المصدر", "سمعت فلانًا")
    assert out["hearing_stated"] is True


def test_tadlis_needs_its_source():
    assert C.tadlis_field("يدلس", "", "عن")["ok"] is False


def test_a_book_reference_must_exist_in_the_index():
    out = C.book_index("صحيح البخاري", "البخاري", index={"صحيح البخاري": "١"})
    assert out["ok"] is True


def test_an_unknown_book_in_the_index_is_refused():
    out = C.book_index("صحيح البخاري", index={"سنن أبي داود": "٢"})
    assert out["ok"] is False


def test_a_book_reference_needs_a_name():
    assert C.book_index("")["ok"] is False


def test_not_finding_a_hadith_is_said_without_absolute_denial():
    out = C.attribute_to_book("حديث", "صحيح مسلم", found=False)
    assert out["absolute_denial"] is False and "لم يُعثر عليه" in out["text"]


def test_finding_the_hadith_states_where():
    out = C.attribute_to_book("حديث", "صحيح مسلم", found=True)
    assert out["found"] is True and "ورد في" in out["text"]


def test_a_printers_ruling_is_separated_from_the_authors():
    out = C.muhaqqiq_ruling("الحديث ضعيف", "المحقق", "١٤١٠")
    assert out["owner"] == "المحقق" and out["separated"] is True


def test_a_ruling_needs_a_known_owner():
    assert C.muhaqqiq_ruling("حكم", "ناشر")["ok"] is False


def test_a_compound_grading_term_is_explained_in_its_own_wording():
    out = C.grading_term("صحيح لغيره")
    assert out["keeps_critic_wording"] is True and "انجبر" in out["meaning"]


def test_hasan_and_sahih_are_different_terms():
    assert C.grading_term("حسن")["meaning"] != C.grading_term("صحيح")["meaning"]


def test_an_unregistered_grading_term_is_refused():
    assert C.grading_term("مقبول")["ok"] is False


def test_hasan_li_ghayrih_is_its_own_subtype():
    out = C.hasan_kind("لغيره", "تعدد الطرق")
    assert out["separate_subtype"] is True and out["kind"] == "لغيره"


def test_hasan_li_dhatih_is_its_own_subtype():
    assert C.hasan_kind("لذاته", "خفيف الضبط")["kind"] == "لذاته"


def test_an_unknown_hasan_kind_is_refused():
    assert C.hasan_kind("مقبول", "سبب")["ok"] is False


def test_fame_does_not_prove_authenticity():
    out = C.fame_tag(True, False)
    assert out["proves_authenticity"] is False and out["fame_separate_from_grade"] is True


def test_a_hadith_without_any_chain_is_marked_unverified():
    out = C.no_isnad_check("قال النبي كذا", has_isnad_or_ref=False)
    assert out["unverified_from_source"] is True


def test_a_hadith_with_a_reference_passes_the_check():
    out = C.no_isnad_check("قال النبي كذا", has_isnad_or_ref=True)
    assert out["checked"] is True


def test_a_chain_check_needs_the_text():
    assert C.no_isnad_check("", has_isnad_or_ref=True)["ok"] is False


def test_a_matching_takhrij_is_recorded():
    out = C.verify_takhrij("أخرجه البخاري ١", matched=True)
    assert out["verified"] is True and out["result"] == "مطابق"


def test_an_unreachable_copy_is_stated_plainly():
    out = C.verify_takhrij("أخرجه مسلم ٢", matched=False, reachable=False)
    assert out["result"] == "تعذر الوصول إلى النسخة" and out["verified"] is False


def test_takhrij_verification_needs_an_attribution():
    assert C.verify_takhrij("", matched=True)["ok"] is False


def test_the_checklist_names_what_is_missing():
    out = C.completeness({"النص": "إنما الأعمال بالنيات", "المصدر": "البخاري"})
    assert out["complete"] is False and "الحكم" in out["missing"]


def test_a_full_record_is_complete():
    out = C.completeness({k: "قيمة" for k in C.CHECKLIST})
    assert out["complete"] is True and out["missing"] == []


def test_completeness_needs_a_record():
    assert C.completeness("نص")["ok"] is False
