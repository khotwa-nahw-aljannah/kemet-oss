from kemet_ext import family_dialogue as F


def test_appreciation_message_uses_specific_points():
    out = F.appreciation_message(["ساعدتوني أراجع", "وفّرتم وقت"])
    assert "ساعدتوني" in out["message"]
    assert F.appreciation_message([])["ok"] is False


def test_family_dialogue_terms():
    out = F.family_dialogue_terms([{"term": "تقييم مستمر", "plain": "درجات طول السنة"}])
    assert out["ok"] is True


def test_translate_school_report_lines():
    out = F.translate_school_report({"الدرجة": 18, "الغياب": 2})
    assert len(out["lines"]) == 2 and "بلا لغة إدارية" in out["rule"]


def test_expectations_agreement_shared():
    out = F.expectations_agreement(["أنجح", "أرتاح"], ["أنجح", "أساعد في البيت"])
    assert out["shared"] == ["أنجح"]


def test_student_privacy_guide_keeps_grades_private():
    out = F.student_privacy_guide(["الدرجات", "الاسم"])
    assert out["private"] == ["الدرجات"] and "الاسم" in out["shareable"]


def test_major_dispute_presents_both():
    out = F.major_dispute("هندسة", "طب")
    assert "نعرض ونسمع" in out["rule"]


def test_family_activity_options():
    assert len(F.family_activity_choice(["مشي"])["options"]) == 3
    assert F.family_activity_choice([])["ok"] is False


def test_independence_request_message():
    out = F.independence_request("محتاج أنظم وقتي")
    assert out["message"].startswith("ممكن نتفق")


def test_family_careers():
    out = F.family_careers([{"person": "عمي", "job": "مهندس"}])
    assert out["careers"][0]["job"] == "مهندس"


def test_school_transition_needs_different_stages():
    assert F.school_transition("إعدادي", "إعدادي")["ok"] is False
    assert len(F.school_transition("إعدادي", "ثانوي")["checklist"]) == 3


def test_family_listening_steps():
    assert len(F.family_listening("الأهل")["steps"]) == 3


def test_gratitude_card_message():
    out = F.gratitude_card("أمي", "المساعدة في المراجعة")
    assert "أمي" in out["message"]
    assert F.gratitude_card("")["ok"] is False


def test_needs_translator_formats_requests():
    out = F.needs_translator(["وقت هادي"])
    assert out["format"][0]["ask"] == "محتاج وقت هادي"


def test_future_dialogue_options():
    out = F.future_dialogue([{"option": "ثانوي أزهري", "pros": "تأسيس", "cons": "ضغط"}])
    assert out["ok"] is True and "لطالب" in out["rule"]


def test_non_academic_support_table():
    assert F.non_academic_support("نوم")["ok"] is True
    assert F.non_academic_support("طقس")["ok"] is False
