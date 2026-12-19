from kemet_ext import career_skills as C


def test_first_cv_requires_core_sections():
    out = C.first_cv({"الاسم": "أحمد"})
    assert out["complete"] is False and "التعليم" in out["missing"]
    assert C.first_cv({"الاسم": "أ", "التعليم": "ثانوي", "المهارات": "حساب"})["complete"] is True


def test_transferable_skills_mapped():
    out = C.transferable_skills([{"experience": "تنظيم فعالية", "skill": "تنسيق"}])
    assert len(out["mapped"]) == 1


def test_interview_sim_flags_short_answers():
    out = C.interview_sim(["عرف بنفسك"], ["أحمد"])
    assert out["too_short"] == [1]
    assert C.interview_sim([])["ok"] is False


def test_community_project_needs_steps():
    assert C.community_project("تنظيف الحي", ["خطوة"])["ok"] is False
    assert C.community_project("تنظيف الحي", ["أ", "ب"])["ok"] is True


def test_allowance_plan_math():
    out = C.allowance_plan(100, [{"amount": 60}, {"amount": 30}])
    assert out["left"] == 10.0 and out["over"] is False
    assert C.allowance_plan(50, [{"amount": 80}])["over"] is True


def test_price_negotiation():
    assert C.price_negotiation("كتاب", 100, 80)["fits"] is True
    assert C.price_negotiation("كتاب", 100, 120)["fits"] is False


def test_ad_check_flags_hype():
    out = C.ad_check(["الأفضل في السوق", "سعر ٢٠ جنيه"])
    assert out["unverifiable"] == ["الأفضل في السوق"]


def test_micro_project_minimum_hours():
    assert C.micro_project("تطبيق", 1)["ok"] is False
    assert C.micro_project("تطبيق", 10)["ok"] is True


def test_worker_rights_refuses_legal_claim():
    out = C.worker_rights(16)
    assert out["legal"] is False
    out2 = C.worker_rights(16, "مصر")
    assert out2["legal"] is False and "مصدر رسمي" in out2["verdict"]


def test_achievement_file_flags_missing_evidence():
    out = C.achievement_file([{"what": "شهادة", "date": "2026-01-01"}])
    assert out["without_evidence"] == ["شهادة"]


def test_pitch_coach_missing_parts():
    out = C.pitch_coach("المشكلة كبيرة")
    assert "حل" in out["missing"] and "فائدة" in out["missing"]


def test_volunteering():
    assert C.volunteering("تعليم", 10)["hours"] == 10
    assert C.volunteering("")["ok"] is False


def test_customer_service_unanswered():
    out = C.customer_service_sim([{"case": "تأخير"}])
    assert out["unanswered"] == ["تأخير"]


def test_savings_goal_months():
    out = C.savings_goal(1200, 200)
    assert out["months"] == 6
    assert C.savings_goal(100, 0)["ok"] is False


def test_job_scam_check_flags():
    out = C.job_scam_check({"pay_first": True, "no_contract": True})
    assert out["risky"] is True and len(out["flags"]) == 2
    assert C.job_scam_check({})["risky"] is False


def test_identity_workshop():
    assert C.identity_workshop(["الأمانة", "الإتقان"])["ok"] is True


def test_workday_sim_totals():
    out = C.workday_sim([{"task": "تقرير", "minutes": 60}])
    assert out["total_minutes"] == 60


def test_idea_cost_sums_parts():
    out = C.idea_cost([{"part": "ورق", "price": 10, "qty": 3},
                       {"part": "طباعة", "price": 5, "qty": 1}])
    assert out["total"] == 35.0


def test_pitch_review_missing_elements():
    out = C.pitch_review("عرض فيه مشكلة", ["مشكلة", "حل"])
    assert out["missing"] == ["حل"]


def test_purchase_decision_budget():
    assert C.purchase_decision("كتاب", 100, 80)["fits"] is True
    assert C.purchase_decision("كتاب", 100, 150)["fits"] is False
