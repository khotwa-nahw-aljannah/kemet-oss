"""التصحيح العادل: خصم واحد للخطأ الواحد، صياغة تانية مش خصم، وإثبات لكل خصم."""
from __future__ import annotations

import pytest

from kemet_ext import correction, grading as g

CUR = g.CurriculumRef("النحو — الصف الأول الثانوي", "2026.1", "abc123456789ab")


def _model() -> correction.Model:
    return correction.Model(
        question="أعرب: كتب الطالب الدرس",
        points=(correction.Point("الفاعل مرفوع", 1.0),
                correction.Point("المفعول منصوب", 1.0),
                correction.Point("الفعل مبني على الفتح", 1.0)),
        source="شرح ابن عقيل ص ١٢")


# ---- ١) تكرار العقوبة
def test_one_root_error_is_deducted_once():
    misses = [g.Miss("الفاعل مرفوع", 1.0, root="إعراب خاطئ", quote="الفاعل منصوب"),
              g.Miss("المفعول منصوب", 1.0, root="إعراب خاطئ", quote="المفعول مرفوع")]
    items = g.deduct(misses, reference="شرح ابن عقيل ص ١٢", curriculum=CUR)
    assert g.total_deduction(items) == 1.0        # مش ٢
    assert items[1].cascaded is True
    assert "امتداد لنفس الخطأ" in items[1].line()


def test_two_different_root_errors_are_deducted_separately():
    misses = [g.Miss("الفاعل مرفوع", 1.0, root="إعراب"),
              g.Miss("الفعل مبني على الفتح", 1.0, root="بناء")]
    items = g.deduct(misses, reference="المرجع", curriculum=CUR)
    assert g.total_deduction(items) == 2.0


# ---- ٢) المعنى
def test_the_same_answer_in_another_wording_is_not_deducted():
    assert g.same_meaning("دايمًا الفاعل مرفوع", "الفاعل مرفوع دايمًا") is True
    assert g.same_meaning("الفاعل مرفوع، والمفعول منصوب", "المفعول منصوب والفاعل مرفوع") is True


def test_a_different_number_is_a_different_answer():
    assert g.same_meaning("الناتج ٤٢", "الناتج ٤٣") is False


def test_filler_words_do_not_change_the_meaning():
    assert g.same_meaning("الفاعل مرفوع يعني كده", "الفاعل مرفوع") is True


# ---- ٣) نوع الحكم
def test_a_right_answer_with_missing_steps_is_not_the_same_as_a_slip():
    assert g.classify(expected="٤٢", answer="٤٢", steps=["١", "٢"]) == g.RIGHT
    right_path = g.classify(expected="الفاعل مرفوع", answer="الفاعل مرفوع",
                            steps=["خطوة واحدة"], expected_steps=["أ", "ب", "ج"])
    assert right_path == g.RIGHT_PATH_WRONG
    slip = g.classify(expected="٤٢", answer="٤٠", steps=["١", "٢", "٣"])
    assert slip == g.PATH_RIGHT_SLIP


def test_a_wrong_answer_with_no_steps_is_wrong():
    assert g.classify(expected="٤٢", answer="٧", steps=[]) == g.WRONG


# ---- ٤) إثبات كل خصم
def test_every_deduction_carries_a_quote_reference_and_curriculum():
    misses = [g.Miss("الفاعل مرفوع", 1.0, root="إعراب", quote="الفاعل منصوب")]
    line = g.deduct(misses, reference="شرح ابن عقيل ص ١٢", curriculum=CUR)[0].line()
    assert "اقتباس" in line and "المرجع" in line and "2026.1" in line


def test_no_deduction_without_a_proven_curriculum():
    with pytest.raises(ValueError):
        g.deduct([g.Miss("الفاعل مرفوع", 1.0)], reference="المرجع",
                 curriculum=g.CurriculumRef("النحو", ""))


def test_a_full_grade_has_verdict_score_and_deductions():
    out = g.grade_answer(_model(), "الفاعل مرفوع والمفعول منصوب",
                         steps=["حددت الفاعل", "حددت المفعول"],
                         misses=[g.Miss("الفعل مبني على الفتح", 1.0, root="بناء",
                                        quote="الفعل معرب")],
                         curriculum=CUR)
    assert out["verdict"] in (g.RIGHT_PATH_WRONG, g.RIGHT, g.PARTIAL)
    assert out["deducted"] == 1.0
    assert out["curriculum"].startswith("النحو")
    assert out["deductions"]


# ---- ٥) الاستئناف
def test_a_failed_attempt_resumes_where_it_stopped():
    store = g.AttemptStore()
    store.save(g.Attempt("a1", question="أعرب", answer="الفاعل مرفوع", stage="received"))
    result = store.resume("a1", expected="الفاعل مرفوع", steps=["خطوة"])
    assert result["verdict"] == g.RIGHT
    assert store.get("a1").stage == "delivered"
    again = store.resume("a1", expected="الفاعل مرفوع", steps=["خطوة"])
    assert again == result                      # مش بيعيد التصحيح من الأول


def test_a_broken_json_answer_is_recovered_not_lost():
    repaired = g.repair_json('{"answer": "الفاعل مرفوع", "score": 2')
    assert repaired["answer"] == "الفاعل مرفوع"
    assert repaired["repaired"] is True


def test_a_cut_stream_keeps_what_arrived_and_says_so():
    out = g.restore_after_cut("الفاعل ", None)
    assert out["complete"] is False and out["answer"] == "الفاعل"
    full = g.restore_after_cut("الفاعل ", "الفاعل مرفوع")
    assert full["complete"] is True and full["answer"] == "الفاعل مرفوع"


# ---- ٦) نتيجة واحدة لكل محاولة
def test_one_result_per_attempt_even_if_asked_twice():
    guard = g.ResultGuard()
    first = guard.deliver("a1", {"verdict": g.RIGHT, "score": 3.0})
    second = guard.deliver("a1", {"verdict": g.RIGHT, "score": 3.0})
    assert first["sent"] is True and first["duplicate"] is False
    assert second["sent"] is False and second["duplicate"] is True
    assert guard.already_sent("a1") is True


def test_two_attempts_get_two_results():
    guard = g.ResultGuard()
    assert guard.deliver("a1", {"score": 1.0})["sent"] is True
    assert guard.deliver("a2", {"score": 2.0})["sent"] is True


# ---- دفعة ٧: الميزان، الموضع، الادعاءات، الشروط، الحشو، التناقض، النفي، الإملاء
def test_the_score_is_shown_unit_by_unit_with_its_position():
    out = g.balance(_model(), "الفاعل مرفوع بس")
    assert out["line"].startswith("1 من 3")
    first = out["rows"][0]
    assert first["state"] == "مقبولة" and first["span"][0] >= 0
    assert first["quote"] == "الفاعل"
    assert out["rows"][1]["state"] == "مرفوضة"


def test_a_mixed_answer_is_judged_claim_by_claim():
    rows = g.classify_claims("الفاعل مرفوع. المفعول مرفوع", _model())
    assert rows[0]["state"] == "صحيح"
    assert rows[1]["state"] == "خاطئ"          # بيتناقض مع «المفعول منصوب»


def test_a_missing_required_condition_changes_the_verdict():
    model = correction.Model(
        question="علل", points=(correction.Point("الفاعل مرفوع", 1.0,
                                                ("الفاعل", "مرفوع"),
                                                required=("لأنه فاعل",)),),
        source="ص ١٢")
    assert g.missing_conditions(model, "الفاعل مرفوع") == ["الفاعل مرفوع: لأنه فاعل"]
    assert g.missing_conditions(model, "الفاعل مرفوع لأنه فاعل") == []


def test_padding_neither_scores_nor_deducts():
    out = g.padding("الفاعل مرفوع وكلام كتير ملوش لازمة هنا", _model())
    assert out["ratio"] > 0 and out["padding_claims"]
    assert "مش بياخد درجة" in out["note"]


def test_an_internal_contradiction_is_reported():
    assert g.contradictions("الفاعل مرفوع وغير مرفوع", _model())


def test_a_flipped_negation_is_wrong_not_a_rewording():
    assert g.negation_flip("الفاعل غير مرفوع", "الفاعل مرفوع") is True
    assert g.negation_flip("الفاعل مرفوع", "الفاعل مرفوع") is False
    assert g.same_meaning("الفاعل غير مرفوع", "الفاعل مرفوع") is False


def test_one_letter_that_changes_the_meaning_is_flagged():
    assert g.spelling_matters("الظابط", "الضابط")
    assert g.spelling_matters("الضابط", "الضابط") == []


def test_a_repeated_root_error_never_doubles_the_deduction():
    misses = [g.Miss("الفاعل مرفوع", 1.0, root="إعراب"),
              g.Miss("المفعول منصوب", 1.0, root="إعراب"),
              g.Miss("الفعل مبني على الفتح", 1.0, root="إعراب")]
    items = g.deduct(misses, reference="ص ١٢", curriculum=CUR)
    assert g.total_deduction(items) == 1.0
    assert sum(1 for item in items if item.cascaded) == 2


# ---- 778/779/780/782
def test_each_part_of_the_question_gets_its_own_verdict():
    out = g.part_scores(_model(), "الفاعل مرفوع بس")
    assert out["done"] == ["الفاعل مرفوع"] or out["done"]
    assert out["missing"] and out["line"].startswith("1 من")


def test_an_answer_to_a_neighbouring_question_is_caught():
    out = g.answers_the_question("ما إعراب الفاعل؟", "المفعول منصوب",
                                 other_questions=("ما إعراب المفعول؟",))
    assert out["answers"] is False and "سؤال تاني" in out["why"]


def test_an_answer_on_topic_passes():
    assert g.answers_the_question("ما إعراب الفاعل؟", "الفاعل مرفوع")["answers"] is True


def test_explain_questions_need_more_than_a_name():
    assert g.required_level("اشرح لماذا الفاعل مرفوع") == "explain"
    assert g.level_ok("مرفوع", "explain")["ok"] is False
    assert g.level_ok("مرفوع لأنه فاعل", "explain")["ok"] is True
    assert g.level_ok("مرفوع", "mention")["ok"] is True


def test_a_right_result_with_a_wrong_reason_is_not_full_marks():
    out = g.grade_result_and_reason("الفاعل مرفوع لأنه مفعول",
                                    "الفاعل مرفوع", "لأنه فاعل")
    assert out["result_ok"] is True and out["reason_ok"] is False
    assert out["score"] == 1.0 and out["of"] == 2.0
    assert "التعليل غلط" in out["verdict"]


def test_a_right_reason_with_a_wrong_result_is_also_split():
    out = g.grade_result_and_reason("المفعول منصوب لأنه فاعل",
                                    "الفاعل مرفوع", "لأنه فاعل")
    assert out["reason_ok"] is True and out["result_ok"] is False
    assert out["score"] == 1.0
