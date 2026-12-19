"""تقييم الإجابة المقالية — C-451 · C-452 · C-453 · C-454 · C-457 · C-458."""
from __future__ import annotations

from app.brain import essay_grade

MODEL = ("الوصال مكروه عند الشافعية؛ لأنه يضر بالبدن ويقطع عن العبادة. "
         "ويباح لمن قوي عليه ألا يضره. والدليل قول النبي صلى الله عليه وسلم "
         "«لا تواصلوا» رواه البخاري.")
QUESTION = "ما حكم الوصال في الصوم عند الشافعية؟"


def test_a_full_answer_is_graded_excellent():
    result = essay_grade.grade(question=QUESTION, model_answer=MODEL,
                               student_answer=("أولًا الوصال مكروه عند الشافعية لأنه يضر بالبدن "
                                               "ويقطع عن العبادة، ثانيًا يباح لمن قوي عليه ألا يضرّه، "
                                               "والدليل «لا تواصلوا» رواه البخاري. الخلاصة: مكروه."),
                               needs_evidence=True)
    assert result["band"] == "ممتاز"
    assert result["missing_points"] == []
    assert result["notes"] == []


def test_an_incomplete_answer_is_named_not_zeroed():
    result = essay_grade.grade(question=QUESTION, model_answer=MODEL,
                               student_answer="الوصال مكروه لأنه يضر بالبدن.")
    assert result["band"] in ("ناقص", "مقبول", "جيد")
    assert result["covered"] >= 1
    assert result["missing_points"]
    assert any("ناقصك" in note for note in result["notes"])


def test_a_short_answer_gets_a_length_note():
    result = essay_grade.grade(question=QUESTION, model_answer=MODEL,
                               student_answer="مكروه")
    assert result["long_enough"] is False
    assert any("قصيرة" in note for note in result["notes"])


def test_missing_structure_is_flagged_only_when_there_are_several_points():
    result = essay_grade.grade(question=QUESTION, model_answer=MODEL,
                               student_answer=("الوصال مكروه عند الشافعية لأنه يضر بالبدن ويقطع عن "
                                               "العبادة ويباح لمن قوي عليه ألا يضره والدليل لا تواصلوا"))
    assert result["structure"] is False
    assert any("ترتيب" in note for note in result["notes"])


def test_evidence_is_required_when_the_question_needs_it():
    without = essay_grade.grade(question=QUESTION, model_answer=MODEL,
                                student_answer=("الوصال مكروه عند الشافعية لأنه يضر بالبدن "
                                                "ويقطع عن العبادة ويباح لمن قوي عليه ألا يضره"),
                                needs_evidence=True)
    with_evidence = essay_grade.grade(question=QUESTION, model_answer=MODEL,
                                      student_answer=("الوصال مكروه عند الشافعية لأنه يضر بالبدن "
                                                      "ويقطع عن العبادة ويباح لمن قوي عليه ألا يضره "
                                                      "والدليل «لا تواصلوا» رواه البخاري"),
                                      needs_evidence=True)
    assert without["evidence"] is False
    assert with_evidence["evidence"] is True
    assert with_evidence["score"] > without["score"]


def test_coverage_is_measured_against_the_model_answer_not_the_length():
    long_but_empty = "الكلام هنا كتير جدًا عن الموضوع بشكل عام من غير أي نقطة من المفتاح خالص"
    result = essay_grade.grade(question=QUESTION, model_answer=MODEL,
                               student_answer=long_but_empty)
    assert result["coverage"] == 0.0
    assert result["band"] == "ناقص"


def test_the_corrector_comment_is_translated():
    assert "ناقصة" in essay_grade.translator("ناقص")
    assert "تكرار" in essay_grade.translator("مكرر")
    assert "خط أوضح" in essay_grade.translator("غير واضح")


def test_an_unclear_comment_asks_instead_of_guessing():
    assert "مش واضح" in essay_grade.translator("؟؟")


def test_two_graders_disagreeing_asks_for_a_third():
    assert essay_grade.two_graders(0.8, 0.75) == ""
    message = essay_grade.two_graders(0.8, 0.4)
    assert "مراجعة تالتة" in message
    assert "مش غلطك" in message
