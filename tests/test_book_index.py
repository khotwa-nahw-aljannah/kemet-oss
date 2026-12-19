"""فهرس الكتب: ميتاداتا من الملفات الحقيقية، والناقص بيتقال."""
from app.brain import book_index


def test_the_index_is_built_from_the_real_curriculum_and_book_files():
    index = book_index.load()

    assert len(index["subjects"]) >= 20
    assert len(index["branches"]) >= 80
    assert index["books"]["fiqh:internal"]["book"] == "كتاب المرشد — فقه شافعي"
    assert index["books"]["fiqh:internal"]["grade"] == "الثاني الثانوي الأزهري"


def test_a_curriculum_branch_carries_its_unit_and_page_range():
    index = book_index.load()
    entry = book_index.enrich({"doc_id": "curriculum:bio", "branch_id": "b1"}, index)

    assert entry["book"] == "أحياء"
    assert entry["unit"]
    assert entry["page"] is not None


def test_a_book_chunk_gets_book_grade_and_page():
    index = book_index.load()
    entry = book_index.enrich({"doc_id": "fiqh:internal", "page": 20,
                               "heading": "الوصال في الصوم"}, index)

    assert entry["book"] == "كتاب المرشد — فقه شافعي"
    assert entry["grade"] == "الثاني الثانوي الأزهري"
    assert entry["page"] == 20
    assert entry["missing"] == ["الوحدة"] or "الوحدة" not in entry["missing"]


def test_an_unknown_document_keeps_its_missing_fields_honest():
    entry = book_index.enrich({"doc_id": "ghost", "page": None}, book_index.load())

    assert entry["book"] == ""
    assert "الكتاب" in entry["missing"] and "الصفحة" in entry["missing"]


def test_a_query_finds_the_matching_branches():
    found = book_index.find(book_index.load(), "الدعامة في النبات")

    assert found and "الدعامة" in found[0]["unit"]


def test_the_page_parser_reads_arabic_ranges():
    assert book_index._pages("الدعامة في النبات والهيكل المحوري (ص٧–٩)") == (7, 9)
    assert book_index._pages("بدون صفحات") == (None, None)


def test_the_register_uses_the_index_to_fill_the_missing_fields():
    from app.brain import source_register

    index = book_index.load()
    register = source_register.build("في ص ٢٠ من الكتاب: الوصال مكروه.",
                                     [{"doc_id": "fiqh:internal", "page": 20}], index=index)

    entry = register["sources"][0]
    assert entry["book"] == "كتاب المرشد — فقه شافعي"
    assert entry["grade"] == "الثاني الثانوي الأزهري"
    assert register["unsupported"] is False
    assert "المصدر: كتاب المرشد" in source_register.describe(register)


def test_end_to_end_the_sources_reach_the_client_frame(monkeypatch, db_session_factory):
    from app.brain import rag_chat
    from tests.test_reply_checks import _build_client

    async def _hit(session, text):
        return [{"doc_id": "fiqh:internal", "page": 20, "heading": "الوصال في الصوم",
                 "body": "الوصال مكروه", "score": 1.0}]

    monkeypatch.setattr(rag_chat, "retrieve", _hit)
    client = _build_client(monkeypatch, db_session_factory,
                           "الوصال في الصوم مكروه عند الشافعية.")
    response = client.post("/api/chat/stream", json={"message": "الوصال في الصوم حكمه إيه؟"})

    assert response.status_code == 200
    assert '"sources"' in response.text
    assert "كتاب المرشد" in response.text
    assert '"source_line"' in response.text


def test_end_to_end_a_missing_source_shows_one_line_not_two(monkeypatch, db_session_factory):
    from app.brain import rag_chat
    from tests.test_reply_checks import _build_client

    async def _no_hits(session, text):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _no_hits)
    client = _build_client(monkeypatch, db_session_factory,
                           "الكتاب بيقول في ص ٢٠ إن الوصال مكروه.")
    response = client.post("/api/chat/stream",
                           json={"message": "الوصال في الصوم حكمه إيه في المنهج؟"})

    assert response.status_code == 200
    assert response.text.count("مالقيتش مصدر موثوق") == 1


def test_english_page_ranges_are_read():
    from app.brain import book_index

    index = book_index.load()
    stats = [b for b in index["branches"].values() if "statistics" in b["book"].lower()]
    assert stats
    assert all(branch["page"] for branch in stats)


def test_a_raw_id_name_is_not_used_as_a_topic():
    from app.brain import book_index

    index = book_index.load()
    assert not book_index._readable("azy_chem_12 — azy_chem_12-b432a1a0.psv")
    assert book_index._readable("1-1 Correlation: basics and Pearson (pp.4-13)")
    assert book_index._readable("السجع (ص١٩٣–٢٠٣)")


def test_a_topic_without_a_page_says_so_instead_of_guessing():
    from app.brain import book_index

    index = book_index.load()
    unknown = [t for t in index["topics"] if t["no_page_reason"] == "unknown"]
    declared = [t for t in index["topics"] if t["no_page_reason"] == "declared"]
    assert unknown and declared
    assert all(t["page"] is None for t in unknown + declared)
    assert all(t["topic"] for t in declared)


def test_the_pointer_names_the_word_that_matched():
    from app.brain import book_index

    line = book_index.pointer_line(book_index.load(), "ازاي أحسب الرقم الهيدروجيني pH")
    assert "الهيدروجيني" in line
    assert "طابقت كلمة" in line
    assert "مش مصدر للجملة" in line


def test_the_pointer_offers_two_topics_when_they_tie():
    from app.brain import book_index

    line = book_index.pointer_line(book_index.load(), "Explain correlation and regression in statistics")
    assert " أو «" in line


def test_no_pointer_for_gibberish():
    from app.brain import book_index

    assert book_index.pointer_line(book_index.load(), "zzz qqq xxx") == ""


def test_the_index_is_read_once_not_on_every_reply():
    from app.brain import book_index

    assert book_index.load() is book_index.load()


def test_normalise_unifies_alef_ta_and_ya():
    from app.brain import book_index

    assert book_index.normalise("إحصاء") == book_index.normalise("احصاء")
    assert book_index.normalise("مدرسة") == book_index.normalise("مدرسه")
    assert book_index.normalise("مُصْطَفَى") == book_index.normalise("مصطفي")


def test_no_branch_is_dropped_by_a_repeated_id():
    from app.brain import book_index

    index = book_index.load()
    # الملف فيه ١١٩ فرع و٨٥ معرّف فريد بس — لو المفتاح معرّف لوحده فروع بتتداس.
    assert len(index["branches"]) == 119
    assert len({branch["book"] for branch in index["branches"].values()}) == 26


def test_the_same_branch_id_in_two_subjects_resolves_by_subject():
    from app.brain import book_index

    index = book_index.load()
    keys = index["branch_by_id"]["azh"]
    assert len(keys) > 1
    entry = book_index.enrich({"doc_id": "curriculum:isl", "branch_id": "azh", "page": None},
                              index)
    assert entry["book"]
