from kemet_ext import data_sources as d


def test_the_search_stops_at_the_page_cap():
    out = d.search_budget(pages=6, records=10, max_pages=5)
    assert out["ok"] is False and "سقف الصفحات" in out["verdict"]


def test_the_search_stops_at_the_record_cap():
    out = d.search_budget(pages=2, records=500, max_records=100)
    assert out["ok"] is False and "سقف السجلات" in out["verdict"]


def test_a_small_search_runs():
    assert d.search_budget(2, 20)["ok"] is True


def test_a_duplicate_across_pages_is_caught():
    out = d.page_consistency([["a", "b"], ["b", "c"]])
    assert out["consistent"] is False and out["duplicates"] == ["b"]


def test_unordered_results_are_called_a_snapshot():
    out = d.page_consistency([["a"], ["b"]], ordered=False)
    assert out["consistent"] is True and out["snapshot"] is True


def test_ordered_results_are_not_a_snapshot():
    assert d.page_consistency([["a"], ["b"]], ordered=True)["snapshot"] is False


def test_created_and_updated_dates_keep_their_meaning():
    assert "تاريخ الإنشاء" in d.dated("created", "2026-12-01")["text"]
    assert "آخر تحديث" in d.dated("updated", "2026-12-10")["text"]


def test_an_unknown_date_kind_is_refused():
    assert d.dated("seen", "x")["ok"] is False


def test_stale_weather_is_not_described_as_current():
    out = d.weather_freshness("2026-12-13T08:00:00", "2026-12-13T12:00:00")
    assert out["ok"] is False and "مش حالة حالية" in out["verdict"]


def test_fresh_weather_passes():
    out = d.weather_freshness("2026-12-13T11:30:00", "2026-12-13T12:00:00")
    assert out["ok"] is True


def test_two_sources_in_different_places_are_not_compared():
    out = d.weather_compare({"place": "القاهرة", "at": "t", "unit": "C", "temp": 20},
                            {"place": "الجيزة", "at": "t", "unit": "C", "temp": 19})
    assert out["ok"] is False and "المكان مختلف" in out["verdict"]


def test_different_sources_show_both_values_without_an_invented_average():
    out = d.weather_compare({"place": "القاهرة", "at": "t", "unit": "C", "temp": 20,
                             "source": "أ"}, {"place": "القاهرة", "at": "t", "unit": "C",
                                              "temp": 22, "source": "ب"})
    assert out["same"] is False and "متوسط مخترع" in out["verdict"]


def test_agreeing_sources_pass():
    out = d.weather_compare({"place": "ق", "at": "t", "unit": "C", "temp": 20},
                            {"place": "ق", "at": "t", "unit": "C", "temp": 20.2})
    assert out["same"] is True


def test_prayer_times_need_a_real_location():
    out = d.prayer_location("القاهرة")
    assert out["ok"] is False and "مش هنفترض مدينة" in out["verdict"]


def test_prayer_times_with_coordinates_pass():
    assert d.prayer_location("دمياط", 31.4, 31.8)["ok"] is True


def test_the_calculation_method_is_shown():
    out = d.prayer_method("egyptian")
    assert out["ok"] is True and "المصرية" in out["label"]


def test_a_failed_source_does_not_change_the_method_silently():
    out = d.prayer_method("egyptian", failed_source=True)
    assert out["ok"] is False and "مش بنغيّر الطريقة" in out["verdict"]


def test_comparing_methods_needs_two():
    assert d.prayer_methods_compare(["egyptian"])["ok"] is False
    assert d.prayer_methods_compare(["egyptian", "umm_al_qura"])["ok"] is True


def test_quran_text_without_a_source_is_refused():
    assert d.quran_text("", "نص")["ok"] is False


def test_quran_text_is_kept_as_returned():
    out = d.quran_text("سورة البقرة، طبعة المدينة", "الحمد لله")
    assert out["text"] == "الحمد لله" and out["unchanged"] is True


def test_an_impossible_verse_reference_is_refused():
    assert d.verse_ref(2, 300, max_ayah=286)["ok"] is False
    assert d.verse_ref(115, 1)["ok"] is False


def test_a_valid_verse_reference_has_a_key():
    assert d.verse_ref(2, 255, max_ayah=286)["key"] == "2:255"


def test_the_verse_layers_are_separate():
    out = d.verse_layers({"arabic": "نص الآية", "translation": "The verse",
                          "tafsir": "تفسير"})
    assert out["ok"] is True and out["layers"]["arabic"] == "نص الآية"


def test_a_verse_without_arabic_text_is_refused():
    assert d.verse_layers({"translation": "x"})["ok"] is False


def test_tafsir_without_attribution_is_not_named():
    out = d.tafsir_attribution("", "", "نص")
    assert out["ok"] is False and "من غير مصدر محدد" in out["verdict"]


def test_tafsir_with_book_and_author_is_attributed():
    out = d.tafsir_attribution("تفسير ابن كثير", "ابن كثير")
    assert out["label"] == "تفسير ابن كثير — ابن كثير"


def test_books_without_an_edition_id_are_not_merged():
    assert d.book_edition({"title": "كتاب"})["ok"] is False


def test_an_edition_with_publisher_and_year_is_described():
    out = d.book_edition({"edition_id": "e1", "publisher": "دار", "year": 1999})
    assert out["ok"] is True and "1999" in out["verdict"]


def test_citation_shows_only_the_available_fields():
    out = d.citation_fields({"title": "ورقة", "authors": ["أ"]})
    assert out["available"]["title"] == "ورقة" and "doi" in out["missing"]


def test_a_complete_citation_has_no_missing_fields():
    out = d.citation_fields({"title": "t", "authors": ["a"], "published": "2026",
                             "journal": "j", "doi": "10.1/x"})
    assert out["missing"] == []


def test_an_arxiv_record_is_labelled_preprint():
    out = d.publication_status({"type": "preprint", "doi": "10.1/x"})
    assert out["status"] == "preprint" and "مش ورقة محكمة" in out["label"]


def test_a_journal_article_is_labelled_published():
    out = d.publication_status({"type": "journal-article", "journal": "Nature"})
    assert out["status"] == "محكمة"


def test_a_doi_alone_does_not_prove_peer_review():
    out = d.publication_status({"doi": "10.1/x"})
    assert out["status"] == "غير معروف" and "مش دليل تحكيم" in out["label"]
