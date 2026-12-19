from kemet_ext.memory import DocumentIndex, chunk_text, normalise


def test_normalisation_treats_alef_forms_as_one_word():
    assert normalise("أحمد") == normalise("احمد")


def test_normalisation_drops_diacritics_and_punctuation():
    assert normalise("مُحَمَّد، ذهب.") == normalise("محمد ذهب")


def test_chunking_splits_on_sentences_and_keeps_all_text():
    text = "الجملة الأولى هنا. الجملة الثانية هنا. الجملة الثالثة هنا."
    chunks = chunk_text(text, size=30)
    assert len(chunks) >= 2
    assert "الأولى" in chunks[0] and "الثالثة" in chunks[-1]


def test_an_empty_document_is_refused():
    idx = DocumentIndex()
    try:
        idx.add("d1", "فاضي", "   ")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_search_finds_the_right_document():
    idx = DocumentIndex()
    idx.add("m1", "ملزمة رياضيات", "المتتابعة الحسابية مجموع حدودها ن على ٢ في أول حد زائد آخر حد.")
    idx.add("m2", "ملزمة كيمياء", "الرابطة التساهمية تنشأ بين ذرتين لا فلزيتين.")
    hits = idx.search("المتتابعة الحسابية")
    assert hits and hits[0].chunk.doc_id == "m1"


def test_search_ranks_the_document_that_repeats_the_term_first():
    idx = DocumentIndex()
    idx.add("a", "أ", "الخلية وحدة بناء. الخلية تحتوي نواة.")
    idx.add("b", "ب", "الذرة أصغر وحدة.")
    assert idx.search("الخلية")[0].chunk.doc_id == "a"


def test_an_unknown_question_returns_not_found():
    idx = DocumentIndex()
    idx.add("m1", "ملزمة", "المتتابعة الحسابية.")
    result = idx.answer("كيف أطبخ الكشري")
    assert result["found"] is False and result["hits"] == []


def test_a_known_question_returns_a_source():
    idx = DocumentIndex()
    idx.add("m1", "ملزمة رياضيات", "المتتابعة الحسابية مجموع حدودها معروف.")
    result = idx.answer("المتتابعة الحسابية")
    assert result["found"] and result["hits"][0]["source"].startswith("ملزمة رياضيات")


def test_adding_the_same_document_twice_replaces_it():
    idx = DocumentIndex()
    idx.add("d1", "نسخة أولى", "نص أول.")
    idx.add("d1", "نسخة ثانية", "نص ثاني.")
    assert idx.documents == ["d1"] and idx.size == 1


def test_removing_a_document_removes_its_chunks():
    idx = DocumentIndex()
    idx.add("d1", "أ", "نص.")
    idx.remove("d1")
    assert idx.size == 0 and idx.search("نص") == []


def test_an_empty_index_answers_not_found():
    assert DocumentIndex().answer("أي حاجة")["found"] is False


# ---- جولة ٣: الفهرس، المقتطف، والرد
def test_the_index_is_rebuilt_only_when_something_changes():
    from kemet_ext import memory as mem

    index = mem.DocumentIndex()
    index.add("d1", "كتاب", "الفاعل مرفوع دايما. المفعول منصوب دايما.")
    index.search("الفاعل")
    assert index._dirty is False
    index.add("d2", "ملزمة", "الحال منصوب.")
    assert index._dirty is True          # اتغيّر: إعادة بناء في البحث الجاي
    index.search("الحال")
    assert index._dirty is False


def test_a_search_only_scores_chunks_that_share_a_word():
    from kemet_ext import memory as mem

    index = mem.DocumentIndex()
    for i in range(20):
        index.add(f"d{i}", f"مستند {i}", f"كلام عادي رقم {i} مالوش علاقة.")
    index.add("target", "نحو", "الفاعل مرفوع والمفعول منصوب.")
    hits = index.search("الفاعل")
    assert [h.chunk.doc_id for h in hits] == ["target"]


def test_the_snippet_ends_at_a_word_not_in_the_middle():
    from kemet_ext import memory as mem

    text = ("جملة أولى واضحة. " * 40)
    out = mem.snippet(text, 100)
    assert out.endswith("…")
    assert not out.rstrip("…").endswith("واضح")     # مش مقطوعة في نص كلمة


def test_a_found_answer_always_carries_a_reply():
    from kemet_ext import memory as mem

    index = mem.DocumentIndex()
    index.add("d1", "نحو", "الفاعل مرفوع دايما في الجملة الفعلية.")
    out = index.answer("الفاعل")
    assert out["found"] is True and out["reply"].strip()
    assert out["hits"][0]["text"].strip()


def test_latin_letters_with_accents_are_folded_not_dropped():
    from kemet_ext import memory as mem

    assert "cafe" in mem.normalise("Café")
    assert mem.normalise("١٢٣") == ["123"]


def test_the_chunk_overlap_does_not_start_in_the_middle_of_a_word():
    from kemet_ext import memory as mem

    pieces = mem.chunk_text("كلمة " * 200, size=60, overlap=25)
    for piece in pieces[1:]:
        assert piece.split()[0] in ("كلمة",)
