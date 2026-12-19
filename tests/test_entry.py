"""اختبارات الباب الواحد: مسار سريع، موديل، ومفيش موديل."""
from __future__ import annotations

import pytest

from kemet_ext import entry, tasks


def _never(_prompt):
    raise AssertionError("الموديل اتنادى وهو مش المفروض")


def test_math_goes_fast_without_model():
    a = entry.respond("12 + 30 * 2", model=_never)
    assert a.source == "fast" and a.capability == "math"
    assert "72" in a.text


def test_design_goes_fast_without_model():
    a = entry.respond("صمم لي بوستر مراجعة", model=_never)
    assert a.source == "fast"
    assert a.artifact and a.mime.startswith("image/")


def test_task_goes_fast_without_model():
    store = tasks.TaskStore()
    a = entry.respond("اعمل مهمة مراجعة النحو بكرة", store=store, model=_never)
    assert a.source == "fast"
    assert store.list(), "المهمة اتسجلت فعلًا"


def test_ambiguous_goes_to_model():
    seen = {}

    def model(prompt):
        seen["prompt"] = prompt
        return "القاهرة مدينة كبيرة."

    a = entry.respond("إيه رأيك في القاهرة", model=model)
    assert a.source == "model"
    assert seen["prompt"]


def test_dialect_normalized_before_model():
    seen = {}

    def model(prompt):
        seen["prompt"] = prompt
        return "تمام"

    a = entry.respond("عاوز أعرف مفيش إيه", model=model)
    assert a.source == "model"
    assert "عاوز" not in seen["prompt"]
    assert any("لهجة" in n for n in a.notes)


def test_no_model_says_so_instead_of_guessing():
    a = entry.respond("إيه رأيك في القاهرة")
    assert a.source == "none"
    assert a.text == entry.NO_MODEL
    assert "مش هخمّن" in a.text


def test_model_error_is_reported_not_hidden():
    def model(_prompt):
        raise RuntimeError("الشبكة وقعت")

    a = entry.respond("إيه رأيك في القاهرة", model=model)
    assert a.source == "none"
    # القرار: نص الكود هو الصح — بيقول الحقيقة بلا ادعاء، ونص الاستثناء الخام
    # مش بيتعرض للطالب. اللي لازم يتأكد إن الفشل **بيتعرض** مش بيتخبى.
    assert a.text == entry.MODEL_FAILED
    assert "مش هخمّن" in a.text
    assert "الشبكة وقعت" not in a.text
    assert any("خطأ من الموديل: RuntimeError" in note for note in a.notes)


def test_empty_model_answer_is_not_padded():
    a = entry.respond("إيه رأيك في القاهرة", model=lambda _p: "   ")
    assert a.source == "none"
    assert "فاضي" in a.text


def test_numbers_without_source_get_a_caveat():
    a = entry.respond("إيه رأيك في القاهرة", model=lambda _p: "المسافة ٢٠ كيلو")
    assert a.source == "model"
    assert entry.NUMBERS_CAVEAT in a.text
    assert any("أرقام" in n for n in a.notes)


def test_numbers_with_source_have_no_caveat():
    a = entry.respond("إيه رأيك في القاهرة", model=lambda _p: "المسافة ٢٠ كيلو",
                      source="https://example.com/x")
    assert entry.NUMBERS_CAVEAT not in a.text


def test_code_answer_kept_verbatim():
    code = "```python\nprint('**x**')\n```"
    a = entry.respond("اكتب لي سطر بايثون", model=lambda _p: code)
    assert "**x**" in a.text


def test_empty_message_asks_instead_of_crashing():
    a = entry.respond("   ", model=_never)
    assert a.source == "none"
    assert a.text


def test_markdown_stripped_from_plain_answer():
    a = entry.respond("إيه رأيك في القاهرة", model=lambda _p: "**القاهرة** كبيرة")
    assert a.text.startswith("القاهرة كبيرة")
