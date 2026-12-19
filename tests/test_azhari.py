"""المنهج الأزهري: نطاق، متون، إعراب، صرف، مصطلحات، فقه، نقل، بلاغة."""
from __future__ import annotations

from kemet_ext import azhari as az


# ١) النطاق
def test_an_in_scope_question_is_matched_to_its_subject():
    match = az.match_scope("إيه إعراب المبتدأ والخبر")
    assert match.in_scope is True
    assert match.subject == "النحو"


def test_an_off_scope_question_says_so():
    match = az.match_scope("إيه أحسن موبايل أشتريه")
    assert match.in_scope is False
    assert "خارج المقرر" in match.line()


# ٢) المتون
def test_a_passage_is_found_in_the_matn():
    out = az.find_in_matn("أقسام الكلام")
    assert out["found"] is True and out["passage"]
    assert "مش نسخة معتمدة" in out["note"]


def test_a_missing_passage_is_not_invented():
    out = az.find_in_matn("زززز غير موجود")
    assert out["found"] is False


# ٣) الإعراب
def test_a_nominal_sentence_is_split_into_mubtada_and_khabar():
    roles = az.irab("العلم نور")
    assert roles[0].role == "مبتدأ"
    assert roles[1].role == "خبر"


def test_a_naasikh_makes_its_noun_mansub():
    roles = az.irab("إن العلم نور")
    assert roles[0].role == "حرف ناسخ"
    assert roles[1].case == "منصوب"


def test_irab_carries_a_confidence_not_a_verdict():
    assert all(0 < role.confidence <= 1 for role in az.irab("العلم نور"))


# ٤) الصرف
def test_a_trilateral_root_is_extracted():
    out = az.wazn("كتاب")
    assert out["shape"] in ("ثلاثي", "رباعي")
    assert out["root_letters"]


def test_a_weak_letter_is_flagged():
    assert az.wazn("قال").get("notes")


# ٥) المصطلحات
def test_a_known_term_is_defined():
    assert "مرفوع" in az.define("المبتدأ")


def test_an_unknown_term_is_admitted():
    assert az.define("مصطلح غريب جدا") == ""
    assert az.unknown_terms("كلام عادي")


# ٦) الفقه
def test_a_masala_is_located_in_its_chapter():
    out = az.locate_masala("حكم المسح في الوضوء")
    assert out["found"] is True
    assert out["chapter"] == "الطهارة"


def test_an_unclear_masala_is_not_guessed():
    assert az.locate_masala("حكم كذا")["found"] is False


# ٧) المذاهب
def test_madhhab_positions_come_from_a_table():
    out = az.compare_madhahib("مسح الرأس")
    assert out["found"] is True
    assert set(out["positions"]) == {"شافعي", "حنفي", "مالكي", "حنبلي"}


def test_a_masala_outside_the_table_is_refused_not_invented():
    out = az.compare_madhahib("مسألة مش موجودة")
    assert out["found"] is False
    assert "دماغي" in out["note"]


# ٨-٩) النقل
def test_a_verified_verse_carries_its_reference():
    out = az.verify_verse("قل هو الله أحد")
    assert out["verified"] is True and out["reference"]


def test_an_unverified_verse_is_refused():
    assert az.verify_verse("نص مش موجود")["verified"] is False


def test_a_known_hadith_names_its_source():
    out = az.verify_hadith("إنما الأعمال بالنيات")
    assert out["verified"] is True
    assert "البخاري" in out["source"]


def test_an_unknown_hadith_is_never_graded():
    out = az.verify_hadith("حديث مش في القاعدة")
    assert out["verified"] is False
    assert out["grade"] == "غير متحقق"


# ١٠) التشكيل
def test_unvocalised_words_are_flagged():
    issues = az.tashkeel_issues("العلم نور")
    assert issues and "من غير تشكيل" in issues[0]


# ١١-١٢) البلاغة
def test_a_simile_is_recognised_by_its_marker():
    assert az.figure_of_speech("كأن الطالب أسد")["figure"] == "تشبيه"


def test_no_marker_means_no_claim():
    assert az.figure_of_speech("الطالب مجتهد")["found"] is False


def test_figures_are_extracted_from_a_passage():
    found = az.extract_figures("كأن القمر مصباح. والطالب مجتهد.")
    assert len(found) == 1


# الحدود
def test_the_limits_are_written():
    limits = az.limits()
    assert set(limits) == {"irab", "hadith", "fiqh", "matn"}
    assert "مش حكم نهائي" in limits["irab"]
