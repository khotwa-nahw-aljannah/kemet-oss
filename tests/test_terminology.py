"""المصطلح والتشكيل والإعراب: فروق بتغيّر الحكم."""
from __future__ import annotations

from kemet_ext import terminology as t


def _book() -> t.SynonymBook:
    book = t.SynonymBook()
    book.allow("نحو", "مبتدأ", "مسند إليه")
    book.allow("نحو", "خبر", "مسند")
    book.refuse("نحو", "فاعل", "مفعول", why="الدور مختلف: الفاعل من يقوم بالفعل")
    return book


# 764 — مرادف مقبول
def test_an_approved_synonym_is_accepted():
    assert _book().judge("نحو", "مبتدأ", "مسند إليه")["verdict"] == "مقبول"


def test_an_unknown_relation_is_not_guessed():
    assert _book().judge("نحو", "مبتدأ", "شيء")["verdict"] == "غير محسوم"


# 765 — مرادف مرفوض علميًا
def test_a_near_synonym_with_a_different_role_is_refused_with_the_reason():
    out = _book().judge("نحو", "فاعل", "مفعول")
    assert out["verdict"] == "مرفوض" and "الدور مختلف" in out["why"]


def test_the_book_is_per_subject():
    book = _book()
    assert book.judge("بلاغة", "مبتدأ", "مسند إليه")["verdict"] == "غير محسوم"


# 766/767 — التشكيل
def test_a_vowel_that_changes_the_meaning_is_a_real_error():
    out = t.diacritic_effect("عَلِم", "عَلَم")
    assert out["kind"] == "meaning" and out["deduct"] is True
    assert "راية" in out["why"] and "فهم" in out["why"]


def test_missing_vowels_on_a_word_with_one_meaning_are_formal_only():
    out = t.diacritic_effect("الكتاب", "الكتابُ")
    assert out["kind"] == "formal" and out["deduct"] is False


def test_different_letters_are_not_a_diacritic_issue():
    assert t.diacritic_effect("قلم", "علم")["kind"] == "different"


# 768/769 — تعدد أوجه الإعراب
def test_a_face_with_a_mismatched_case_is_inconsistent():
    assert t.face_consistent(t.Face("فاعل مرفوع", "مرفوع", "فاعل")) is True
    assert t.face_consistent(t.Face("فاعل منصوب", "منصوب", "فاعل")) is False


def test_any_approved_face_in_the_context_is_accepted():
    faces = [t.Face("خبر", "مرفوع", "مبتدأ"), t.Face("فاعل", "مرفوع", "فاعل")]
    out = t.pick_valid_face("مبتدأ مرفوع", faces)
    assert out["ok"] is True and out["face"] == "خبر"


def test_an_answer_that_matches_no_face_is_not_accepted():
    faces = [t.Face("فاعل", "مرفوع", "فاعل")]
    assert t.pick_valid_face("مفعول منصوب", faces)["ok"] is False


# 773/774 — الحروف المتشابهة والقراءات
def test_a_similar_letter_is_a_possible_reading_not_an_error():
    assert t.ambiguous_match("بيت", "تيت")["ok"] is True
    assert t.ambiguous_match("صبر", "ضبر")["ok"] is True


def test_a_clearly_different_word_is_not_excused():
    assert t.ambiguous_match("كتاب", "قلم")["ok"] is False


def test_every_reading_keeps_the_word_length():
    words = t.readings("بيت")
    assert "بيت" in words and all(len(word) == 3 for word in words)
