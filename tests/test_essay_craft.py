from kemet_ext import essay_craft as E


def test_problem_to_issue():
    assert E.problem_to_issue("مشكلة")["ok"] is False
    out = E.problem_to_issue("مشكلة", "قضية")
    assert out["issue"] == "قضية"


def test_ideas_bank():
    out = E.ideas_bank(["أ"], ["أ", "ب"])
    assert out["fresh"] == ["ب"] and out["repeat"] == ["أ"]
    assert E.ideas_bank(["أ"], ["أ"])["ok"] is False
    assert E.ideas_bank([], [])["ok"] is False


def test_opposing_concepts():
    assert E.opposing_concepts("أ", "ب", True)["pass"] is True
    assert E.opposing_concepts("أ", "ب", False)["pass"] is False
    assert E.opposing_concepts("", "ب", True)["ok"] is False


def test_general_specific():
    assert E.general_to_specific("فكرة", "مثال", True)["pass"] is True
    assert E.general_to_specific("فكرة", "مثال", False)["pass"] is False
    assert E.specific_to_general(["أ"])["ok"] is False
    assert E.specific_to_general(["أ"], "دلالة")["general"] == "دلالة"


def test_solutions_priority():
    out = E.solutions_priority([{"solution": "أ", "impact": 2}, {"solution": "ب", "impact": 5}])
    assert out["order"][0] == "ب"
    assert E.solutions_priority([{"solution": "أ"}])["ok"] is False
    assert E.solutions_priority([])["ok"] is False


def test_challenges_and_opening():
    assert E.challenges_paragraph(["فائدة"], [])["ok"] is False
    assert E.challenges_paragraph(["فائدة"], ["تحدٍّ"])["ok"] is True
    assert E.intellectual_opening("سؤال")["ok"] is False
    assert E.intellectual_opening("سؤال", "افتتاحية")["opening"] == "افتتاحية"


def test_conclusions():
    assert E.conclusion_recommendation("خاتمة")["ok"] is False
    assert E.conclusion_recommendation("خاتمة", "توصية")["ok"] is True
    assert E.bounded_open_conclusion("خاتمة", "موضوع")["ok"] is True
    assert E.bounded_open_conclusion("خاتمة", "موضوع", opens_new=True)["ok"] is False
    assert E.one_sentence_conclusion("جملة قصيرة")["ok"] is True
    assert E.one_sentence_conclusion(" ".join(["كلمة"] * 40))["ok"] is False


def test_progression_and_paragraph():
    assert E.gradual_progression("أ", "ب")["ok"] is False
    assert E.gradual_progression("أ", "ب", "تمهيد")["ok"] is True
    assert E.explanatory_paragraph("مفهوم")["ok"] is False
    assert E.explanatory_paragraph("مفهوم", "كيف", "لماذا")["ok"] is True


def test_split_layers():
    assert E.split_layers("جملة واحدة", ["تعريف", "رأي"])["ok"] is False
    assert E.split_layers("أولى. تانية.", ["تعريف", "رأي"])["ok"] is True
    assert E.split_layers("", [])["ok"] is False


def test_time_and_connectors():
    assert E.time_transition_check(["ماضي", "حاضر"])["ok"] is True
    assert E.time_transition_check(["ماضي", "مستقبل"])["ok"] is False
    assert E.time_transition_check(["ماضي", "غدًا"])["ok"] is False
    assert E.contrast_connector_check("جملة", "جملة")["ok"] is False
    assert E.contrast_connector_check("أ", "ب")["ok"] is True
    assert E.reason_connector_check("الفاعل مرفوع", "لأن الفاعل مرفوع")["ok"] is True
    assert E.reason_connector_check("الفاعل مرفوع", "لأن الجو حار")["ok"] is False
    assert E.inference_connector_check("مقدمة", "مقدمة")["ok"] is False
    assert E.inference_connector_check("مقدمة", "نتيجة")["ok"] is True


def test_example_and_levels():
    assert E.example_after_idea("فكرة", "مثال", True)["pass"] is True
    assert E.importance_levels([{"level": "أهم"}, {"level": "هامشي"}])["ok"] is True
    assert E.importance_levels([{"level": "أهم"}])["ok"] is False
    assert E.discourse_levels("فقرة", ["عام", "شخصي"])["ok"] is False
    assert E.discourse_levels("فقرة", ["عام"])["ok"] is True


def test_summaries():
    assert E.summary_order(["أ", "ب"], ["ب", "أ"])["ok"] is False
    assert E.summary_order(["أ", "ب"], ["أ", "ب"])["ok"] is True
    assert E.explanatory_summary("ملخص")["ok"] is False
    assert E.explanatory_summary("ملخص", ["علاقة"])["ok"] is False
    assert E.narrative_summary("ملخص فيه حدث", "حدث")["ok"] is True
    assert E.narrative_summary("ملخص", "حدث")["ok"] is False


def test_copied_and_title():
    assert E.copied_sentence("جملة", "جملة")["copied"] is True
    assert E.copied_sentence("صياغة جديدة", "نص أصلي مختلف تمامًا")["copied"] is False
    assert E.summary_title("عنوان", "ملخص فيه عنوان")["ok"] is True
    assert E.summary_title("شيء", "ملخص")["ok"] is False
    assert E.governing_idea("جملة", True)["ok"] is False
    assert E.governing_idea("فكرة", False, "الفكرة")["main"] == "الفكرة"


def test_oral_and_decorative():
    assert E.oral_summary_check("ملخص")["ok"] is False
    assert E.oral_summary_check("ملخص", "شرح")["ok"] is True
    assert E.decorative_language("نص فيه زخرفة", ["زخرفة"])["ok"] is False
    assert E.decorative_language("نص بسيط", [])["ok"] is True


def test_style_and_example_quality():
    assert E.style_topic_fit("تحليلي", "علمي", emotional=True)["ok"] is False
    assert E.style_topic_fit("تحليلي", "علمي", emotional=False)["ok"] is True
    assert E.exam_example_quality("مثال", "فكرة", relevant=False)["ok"] is False
    assert E.length_fit(100, 100)["ok"] is True
    assert E.length_fit(300, 100)["ok"] is False
    assert E.style_independence("نص فيه قالب", ["قالب"])["ok"] is False


def test_topics():
    assert E.religious_occasion("رمضان", "نص", True)["ok"] is True
    assert E.religious_occasion("رمضان", "نص", False)["pass"] is False
    assert E.purpose_distinction("العلم", "أ", "العمل", "ب")["ok"] is True
    assert E.purpose_distinction("العلم", "أ", "العمل", "أ")["ok"] is False
    assert E.homeland_responsibility(3, [])["ok"] is False
    assert E.homeland_responsibility(3, ["دور"])["ok"] is True
    assert E.environment_essay(["سبب"], [])["missing"] == ["الحلول"]
    assert E.technology_both_sides(["ميزة"], [])["missing"] == ["الأضرار"]
    assert E.youth_roles(["دور"], ["تحدٍّ"])["ok"] is True
    assert E.arabic_language_preservation("أهمية")["ok"] is False
    assert E.arabic_language_preservation("أهمية", ["مظهر"])["ok"] is True


def test_witnesses():
    assert E.witness_position("فقرة فيها شاهد", "شاهد", True)["ok"] is True
    assert E.witness_position("فقرة", "شاهد", True)["ok"] is False
    assert E.witness_to_application("شاهد")["ok"] is False
    assert E.witness_to_application("شاهد", "تطبيق")["ok"] is True
    assert E.citation_overload(2, 10)["ok"] is True
    assert E.citation_overload(8, 10)["ok"] is False
    assert E.witness_context("شاهد")["ok"] is False
    assert E.witness_context("شاهد", "تمهيد")["ok"] is True


def test_balance_and_tests():
    assert E.balanced_essay(["مؤيد"], [])["ok"] is False
    assert E.balanced_essay(["مؤيد"], ["اعتراض"])["ok"] is True
    assert E.paragraph_deletion_test("فقرة", "فكرة", False)["necessary"] is False
    assert E.paragraph_order_test(["أ"], ["ب"], True)["switch"] is True
    assert E.first_last_impression("بداية", "نهاية")["ok"] is True
    assert E.first_last_impression("نفس البداية تماما هنا", "نفس البداية تماما هنا")["ok"] is False
