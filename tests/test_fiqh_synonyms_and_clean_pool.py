"""مرادفات المنهج + بركة فقه نضيفة (١٩ ديسمبر ٢٠٢٦)."""

from app.brain import rag_chat, synonyms


def test_student_words_are_expanded_to_book_words():
    out = synonyms.expand("ما هي مفسدات الصوم؟")
    assert "مفطرات" in out
    assert "مفسدات" in out  # السؤال نفسه بيفضل زي ما هو


def test_expansion_leaves_a_normal_question_alone():
    assert synonyms.expand("ما حكم صلاة الجماعة؟").strip().startswith("ما حكم")


def test_the_ocr_school_books_are_out_of_the_fiqh_pool():
    hits = [
        {"doc_id": "book-text:fiqh_shafii_fiqh_shafii_75_103",
         "body": "الصوم يفسد بالمفطرات " * 20, "rank": 3.0},
        {"doc_id": "book-text:mubdic_0167", "body": "الصوم يفسد بالمفطرات " * 20, "rank": 0.9},
    ]
    kept = rag_chat.matching_hits("ما حكم صلاة الجماعة في الإسلام؟", hits)
    assert all(not str(h["doc_id"]).startswith("book-text:fiqh_shafii")
               for h in kept)


def test_the_clean_book_is_preferred_when_both_are_present():
    hits = [
        {"doc_id": "book-text:fiqh_hanafi_fiqh_hanafi_133_18",
         "body": "الصوم يفسد بالمفطرات " * 20, "rank": 3.0},
        {"doc_id": "book-text:mubdic_0167", "body": "الصوم يفسد بالمفطرات " * 20, "rank": 0.9},
    ]
    kept = rag_chat.matching_hits("ما هي مفسدات الصوم؟", hits)
    assert kept and str(kept[0]["doc_id"]).startswith("book-text:mubdic_")
