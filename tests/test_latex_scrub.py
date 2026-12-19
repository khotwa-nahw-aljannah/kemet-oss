"""رد الكيمياء: LaTeX خام ومكرر مرتين (١٩ ديسمبر ٢٠٢٦)."""

import inspect

from app.brain import drafting
from app.brain.latex_scrub import dedupe, looks_like_math, polish, scrub

DOUBLED = (
    "عدد مولات ثاني أكسيد الكربون الناتجة هو 2.75 مول. الشرح:\n"
    "1. نكتب المعادلة:$CH_4 + 2O_2 \\rightarrow CO_2 + 2H_2O$.\n"
    "2. الكتلة المولية ($CH_4$): $12 + (4 \\times 1) =16$ جرام/مول.\n"
    "3. عدد المولات: $44 \\div 16 = 2.75$ مول.\n\n"
    "النتيجة النهائية:\n2.75 مول.\n\n"
    "عدد مولات ثاني أكسيد الكربون الناتجة هو 2.75 مول. الشرح:\n"
    "1. نكتب المعادلة:$CH_4 + 2O_2 \\rightarrow CO_2 + 2H_2O$.\n"
    "2. الكتلة المولية ($CH_4$): $12 + (4 \\times 1) = 16$ جرام/مول.\n"
    "3. عدد المولات: $44 \\div 16 = 2.75$ مول.\n\n"
    "النتيجة النهائية:\n2.75 مول.\n"
)


def test_chemistry_symbols_become_readable():
    out = scrub("$CH_4 + 2O_2 \\rightarrow CO_2 + 2H_2O$")
    assert "$" not in out and "\\" not in out
    assert "CH₄" in out and "→" in out and "CO₂" in out


def test_division_and_multiplication_signs():
    out = scrub("$44 \\div 16 = 2.75$")
    assert out == "44 ÷ 16 = 2.75"
    assert "×" in scrub("$4 \\times 1$")


def test_the_doubled_answer_is_printed_once():
    out = polish(DOUBLED)
    assert out.count("الشرح") == 1
    assert out.count("2.75") < DOUBLED.count("2.75")


def test_polish_never_returns_empty():
    assert polish("نص عادي") != ""
    assert polish(DOUBLED).strip() != ""


def test_a_normal_answer_is_untouched():
    plain = "الطالب مبتدأ مرفوع وعلامة رفعه الضمة."
    assert polish(plain) == plain
    assert dedupe(plain) == plain


def test_math_detection():
    assert looks_like_math("ما حكم صلاة الجماعة؟") is False
    assert looks_like_math("$CH_4$") is True


def test_the_message_path_polishes_the_reply():
    assert "latex_scrub" in inspect.getsource(drafting.BrainService._ask)


def test_the_app_chat_path_polishes_the_reply():
    from app import api
    assert "latex_scrub" in inspect.getsource(api)


def test_fraction_and_root_become_readable():
    assert scrub("$\\frac{44}{16} = 2.75$") == "44/16 = 2.75"
    assert "√(9)" in scrub("$\\sqrt{9}$")
