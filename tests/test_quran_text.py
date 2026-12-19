from kemet_ext import quran_text as Q


def test_a_text_matching_the_uthmani_reference_passes():
    out = Q.uthmani_check("بسم الله الرحمن الرحيم", "بسم الله الرحمن الرحيم")
    assert out["matches_uthmani"] is True and out["differences"] == []


def test_a_modern_spelling_difference_is_located():
    out = Q.uthmani_check("بسم الله الرحمن الرحيم", "بسم الله الرحمن الرحيم")
    assert out["matches_uthmani"] is True


def test_a_changed_word_is_reported_by_position():
    out = Q.uthmani_check("بسم الله الرحيم", "بسم الله الرحمن الرحيم")
    assert out["matches_uthmani"] is False and out["differences"]


def test_the_check_needs_the_reference_text():
    assert Q.uthmani_check("نص", "")["ok"] is False


def test_an_exact_verse_is_a_full_verse():
    out = Q.verse_bounds("قل هو الله أحد", ["قل هو الله أحد"])
    assert out["full_verse"] is True and out["excerpt"] is False


def test_a_piece_of_a_verse_is_named_an_excerpt():
    out = Q.verse_bounds("قل هو الله", ["قل هو الله أحد"])
    assert out["excerpt"] is True and out["full_verse"] is False


def test_an_unmatched_quote_is_refused():
    out = Q.verse_bounds("نص ليس من المرجع", ["قل هو الله أحد"])
    assert out["ok"] is False


def test_verse_bounds_need_reference_verses():
    assert Q.verse_bounds("قل هو الله أحد", [])["ok"] is False


def test_the_counting_system_travels_with_the_verse_number():
    out = Q.basmala_numbering("العد الكوفي", "٧")
    assert out["system"] == "العد الكوفي" and out["assumes_unified_numbering"] is False


def test_an_unknown_counting_system_is_refused():
    assert Q.basmala_numbering("العد المصري", "٧")["ok"] is False


def test_a_verse_number_needs_its_system():
    assert Q.basmala_numbering("العد الكوفي", "")["ok"] is False


def test_a_canonical_surah_name_is_accepted():
    assert Q.surah_name("الإخلاص")["canonical"] is True


def test_a_documented_alternative_name_maps_to_the_canonical_one():
    out = Q.surah_name("فاتحة الكتاب")
    assert out["name"] == "الفاتحة" and out["alias_of"] == "الفاتحة"


def test_an_undocumented_name_is_refused():
    assert Q.surah_name("سورة الجمعة الصغيرة")["ok"] is False


def test_a_documented_alias_can_be_accepted_with_a_note():
    out = Q.surah_name("سورة الجمعة الصغيرة", documented_alias=True)
    assert out["documented_alias"] is True and out["canonical"] is False


def test_a_verse_is_refused_when_it_belongs_to_another_surah():
    out = Q.verse_position("قل هو الله أحد", "الفلق", "الإخلاص")
    assert out["ok"] is False and out["actual"] == "الإخلاص"


def test_a_matching_position_passes():
    out = Q.verse_position("قل هو الله أحد", "الإخلاص", "الإخلاص")
    assert out["ok"] is True


def test_position_check_needs_both_surah_names():
    assert Q.verse_position("نص", "الإخلاص", "")["ok"] is False


def test_a_repeated_phrase_asks_which_one_is_meant():
    out = Q.repeated_phrase("الرحمن الرحيم", ["الفاتحة:٣", "الرحمن:١"])
    assert out["needs_disambiguation"] is True and len(out["places"]) == 2


def test_a_single_occurrence_needs_no_disambiguation():
    out = Q.repeated_phrase("عبارة", ["الفاتحة:١"])
    assert out["needs_disambiguation"] is False


def test_a_repeated_phrase_needs_its_places():
    assert Q.repeated_phrase("عبارة", [])["ok"] is False


def test_two_verses_differing_in_one_word_show_the_difference():
    out = Q.similar_verses("قل هو الله أحد", "قل هو الله اثنان")
    assert out["position"] == 4 and out["first_word"] == "أحد"


def test_identical_verses_are_not_similar_verses():
    assert Q.similar_verses("قل هو الله أحد", "قل هو الله أحد")["ok"] is False


def test_verses_of_different_length_are_not_a_one_word_difference():
    assert Q.similar_verses("قل هو الله أحد", "قل هو الله")["ok"] is False


def test_an_added_word_is_pulled_out_of_the_quote():
    out = Q.extra_word_in_quote("قل هو الله أحد أي التوحيد", "قل هو الله أحد")
    assert out["extras"] == ["أي", "التوحيد"] and out["treat_as_explanation"] is True


def test_a_clean_quote_has_no_extras():
    out = Q.extra_word_in_quote("قل هو الله أحد", "قل هو الله أحد")
    assert out["clean"] is True


def test_extra_word_check_needs_the_reference():
    assert Q.extra_word_in_quote("نص", "")["ok"] is False


def test_a_dropped_word_is_located_without_rewriting_the_verse():
    out = Q.missing_word("بسم الله الرحيم", "بسم الله الرحمن الرحيم")
    assert out["complete"] is False and out["auto_rewrite"] is False
    assert out["missing"][0]["word"] == "الرحمن"


def test_a_complete_quote_has_nothing_missing():
    out = Q.missing_word("قل هو الله أحد", "قل هو الله أحد")
    assert out["complete"] is True and out["missing"] == []


def test_a_variant_reading_names_its_qiraa_and_riwaya():
    out = Q.qiraa_variant("ملك", "قراءة نافع", "ورش")
    assert out["qiraa"] == "قراءة نافع" and out["single_wording_claim"] is False


def test_a_variant_reading_without_its_riwaya_is_refused():
    assert Q.qiraa_variant("ملك", "قراءة نافع", "")["ok"] is False


def test_the_default_reading_is_hafs():
    out = Q.hafs_check("قل هو الله أحد", "قل هو الله أحد")
    assert out["riwaya"] == "حفص" and out["matches"] is True


def test_a_text_from_another_reading_does_not_match_hafs():
    out = Q.hafs_check("قل هو الله اثنان", "قل هو الله أحد")
    assert out["matches"] is False


def test_hafs_check_needs_the_reference():
    assert Q.hafs_check("نص", "")["ok"] is False


def test_a_qari_attribution_needs_its_riwaya():
    assert Q.qari_attribution("عاصم")["ok"] is False


def test_a_qari_attribution_with_its_riwaya_passes():
    out = Q.qari_attribution("عاصم", "حفص", "الشاطبية")
    assert out["name_only"] is False and out["tariq"] == "الشاطبية"


def test_different_tashkeel_is_detected():
    out = Q.tashkeel_check("قل هو الله أحد", "قُلْ هُوَ اللَّهُ أَحَدٌ")
    assert out["same_tashkeel"] is False and out["letters_match"] is True


def test_tashkeel_is_never_generated_alternatively():
    out = Q.tashkeel_check("قُلْ", "قُلْ")
    assert out["generate_alternative"] is False and out["same_tashkeel"] is True


def test_tashkeel_check_needs_the_reference():
    assert Q.tashkeel_check("نص", "")["ok"] is False
