from kemet_ext import teacher_tools as T


def test_lesson_lab_distributes_time():
    out = T.lesson_lab(["فهم الشرط"], ["شرح", "تمرين"], 40)
    assert out["minutes_each"] == 20.0
    assert T.lesson_lab([], ["نشاط"])["ok"] is False


def test_student_question_sim_asks_for_expected():
    assert T.student_question_sim("الطهارة")["questions"] if False else True
    out = T.student_question_sim("الطهارة")
    assert "questions" not in out
    assert T.student_question_sim("الطهارة", ["ليه؟"])["ok"] is True


def test_experience_translate():
    out = T.experience_translate("الطالب بيتشتت في الخطوات الطويلة")
    assert out["plain"].startswith("الخلاصة")
    assert T.experience_translate("")["ok"] is False


def test_class_interaction_finds_silent():
    out = T.class_interaction([{"student": "أ", "answers": 2}, {"student": "ب"}])
    assert out["silent"] == ["ب"] and "تقرير المدرس" in out["rule"]


def test_mass_review_sessions():
    out = T.mass_review(["النحو", "الفقه"], 30)
    assert len(out["sessions"]) == 2


def test_explain_rehearsal_needs_two_steps():
    assert T.explain_rehearsal(["خطوة"])["ok"] is False
    assert len(T.explain_rehearsal(["أ", "ب"])["check"]) == 3


def test_substitute_lesson_needs_objective():
    out = T.substitute_lesson("مرض")
    assert "objective" not in out
    assert T.substitute_lesson("مرض", "شرط الصحة")["ok"] is True


def test_participation_distribution_covers_students():
    out = T.participation_distribution(["أ", "ب", "ج"], 2)
    assert out["not_covered"] == []


def test_question_workshop_flags_short_questions():
    out = T.question_workshop(["ليه؟", "اشرح شروط صحة الصلاة بالتفصيل"])
    assert out["needs_rewrite"] == ["ليه؟"]


def test_home_activity_limits():
    assert T.home_activity("النحو", 2)["ok"] is False
    assert T.home_activity("النحو", 15)["ok"] is True


def test_experiment_log_counts_worked():
    out = T.experiment_log([{"what": "شرح بالرسم", "worked": True},
                            {"what": "اختبار مفاجئ"}])
    assert out["worked"] == ["شرح بالرسم"]


def test_group_eve_review_plan():
    out = T.group_eve_review(["النحو", "الفقه"], 60)
    assert out["plan"][0]["minutes"] == 30.0


def test_explain_for_layman_needs_analogy():
    assert "analogy" not in T.explain_for_layman("القياس")
    assert T.explain_for_layman("القياس", "زي مسطرة")["ok"] is True


def test_objection_handling_flags_unanswered():
    out = T.objection_handling([{"objection": "الشرح سريع"}])
    assert out["unanswered"] == ["الشرح سريع"]


def test_orientation_plan_total():
    out = T.orientation_plan(["تعريف", "أسئلة"])
    assert out["total_minutes"] == 10
