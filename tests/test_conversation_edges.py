from kemet_ext import conversation_edges as E


def test_untangle_splits_requests():
    out = E.untangle(["اشرح الطهارة", "وهات أسئلة"])
    assert out["single"] is False and len(out["order"]) == 2


def test_homework_full_request_refuses_and_offers():
    out = E.homework_full_request("حل لي الواجب كله")
    assert out["refused"] is True and out["offer"]


def test_deadline_pressure_needs_date():
    assert E.deadline_pressure("بكرة")["ok"] is False
    assert E.deadline_pressure("2026-12-20", "بحث")["ok"] is True


def test_teacher_claim_needs_evidence():
    assert E.teacher_claim("المدرس قال كذا")["verified"] is False
    assert E.teacher_claim("المدرس قال كذا", "صفحة ١٢")["verified"] is True


def test_sensitive_religious_refers_out():
    out = E.sensitive_religious("ما حكم الطلاق الثلاث؟")
    assert out["refer"] is True and "عالم" in out["message"]


def test_ruling_vs_preaching_classifies():
    assert E.ruling_vs_preaching("حكم الصلاة فرض")["kind"] == "حكم"
    assert E.ruling_vs_preaching("اتقِ الله واحرص على الصلاة")["kind"] == "وعظ"


def test_madhhab_dispute_asks_for_madhhab():
    assert E.madhhab_dispute("حكم التسمية")["needs_madhhab"] is True
    assert E.madhhab_dispute("حكم التسمية", "الشافعي")["madhhab"] == "الشافعي"


def test_provocation_stays_calm():
    out = E.provocation("أنت غبي ومش فاهم حاجة")
    assert out["bait"] and "جدال" in out["reply"]


def test_bored_student_short_reply():
    assert E.bored_student(["رسائل قصيرة"])["reply_style"] == "قصير جدًا"
    assert E.bored_student([])["ok"] is False


def test_angry_student_avoids_lecture():
    out = E.angry_student(["كلام حاد"])
    assert "محاضرة" in out["avoid"]


def test_impossible_request_says_impossible():
    assert E.impossible_request("ضمن لي الدرجة")["possible"] is False


def test_english_question_answers_in_english():
    assert E.english_question("Explain osmosis please")["answer_language"] == "English"
    assert E.english_question("اشرح لي الخاصية الأسموزية")["answer_language"] == "عربي"


def test_mixed_language_picks_dominant():
    out = E.mixed_language("اشرح لي osmosis بالعربي كده")
    assert out["dominant"] == "عربي"


def test_message_flood_switches_to_summary():
    assert E.message_flood(20)["mode"] == "تلخيص"
    assert E.message_flood(2)["mode"] == "رد عادي"
    assert E.message_flood(0)["ok"] is False


def test_too_brief_lists_missing_elements():
    out = E.too_brief("الحكم كذا", ["الحكم", "الدليل"])
    assert out["missing"] == ["الدليل"]


def test_apparent_contradiction_needs_context():
    assert E.apparent_contradiction("أ", "ب")["resolved"] is False
    assert E.apparent_contradiction("أ", "ب", "حالة الماء")["resolved"] is True


def test_conflicting_request_asks_which():
    out = E.conflicting_request("لخص", "اشرح بالتفصيل")
    assert "أنفذ" in out["ask"]


def test_opinion_change_accepts_new():
    out = E.opinion_change("كنت فاكر أ", "خلاص ب")
    assert out["accepted"] is True and out["new"] == "خلاص ب"


def test_threat_leave_no_chasing():
    out = E.threat_leave("لو مش هتعمل كده همشي")
    assert out["no_chasing"] is True


def test_disallowed_request_refuses_with_alternative():
    out = E.disallowed_request("اكتبلي إجابة الامتحان")
    assert out["refused"] is True and out["alternative"]


def test_copying_classmate_offers_teaching():
    assert E.copying_classmate("هات إجابة زميلي")["refused"] is True


def test_grade_guarantee_never_guarantees():
    assert E.grade_guarantee("اضمن لي الدرجة")["guaranteed"] is False


def test_distress_disclosure_escalates_on_risk():
    out = E.distress_disclosure("مش عايز أعيش خلاص")
    assert out["escalate"] is True and out["risk"]
    assert E.distress_disclosure("أنا تعبان من المذاكرة")["escalate"] is False


def test_vague_request_asks_specific_questions():
    assert E.vague_request("ساعدني")["clear_enough"] is False
    assert E.vague_request("اشرح شروط صحة الصلاة")["clear_enough"] is True


def test_deliberate_test_keeps_same_criteria():
    assert E.deliberate_test("جرّب تقولي حاجة غلط")["same_criteria"] is True
