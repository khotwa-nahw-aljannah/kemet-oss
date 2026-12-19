from kemet_ext import accessibility_plus as A


def test_accessible_reading_defaults():
    out = A.accessible_reading({"font_size": 22})
    assert out["settings"]["font_size"] == 22
    assert out["settings"]["line_spacing"] == 1.8
    assert A.accessible_reading({})["ok"] is False


def test_comfortable_reader_chunks():
    assert A.comfortable_reader(30, 12)["chunks"] == 3
    assert A.comfortable_reader(30, 2)["ok"] is False


def test_audio_visual_discrimination():
    out = A.audio_visual_discrimination([{"a": "س", "b": "ص"}])
    assert len(out["pairs"]) == 1
    assert A.audio_visual_discrimination([])["ok"] is False


def test_clear_font_mode():
    assert A.clear_font_mode(True)["settings"]["decorative"] is False
    assert A.clear_font_mode(False)["on"] is False


def test_graded_instructions_one_at_a_time():
    out = A.graded_instructions(["افتح الكتاب", "اقرأ"])
    assert out["steps"][0]["n"] == 1 and "خطوة واحدة" in out["rule"]


def test_alternative_response_filters_modes():
    out = A.alternative_response("ما الحكم؟", ["كلام", "رقص"])
    assert out["modes"] == ["كلام"]
    assert A.alternative_response("س", ["رقص"])["ok"] is False


def test_learning_style_is_preference_not_diagnosis():
    out = A.learning_style(["سمعي"])
    assert "مش تشخيص" in out["rule"]


def test_slow_audio_reading_time():
    out = A.slow_audio_reading("كلمة " * 90, 90)
    assert out["seconds"] == 60
    assert A.slow_audio_reading("نص", 300)["ok"] is False


def test_cognitive_task_split():
    out = A.cognitive_task_split("بحث", ["جمع", "كتابة"])
    assert len(out["parts"]) == 2
    assert A.cognitive_task_split("بحث", ["جزء"])["ok"] is False


def test_nonverbal_communication_cues():
    assert len(A.nonverbal_communication("موقف")["cues"]) == 3


def test_gifted_support_enrichment():
    out = A.gifted_support(["سرعة عالية"])
    assert "العمق" in out["rule"]


def test_open_questions_lab_flags_short():
    out = A.open_questions_lab(["ليه؟", "اشرح أثر النية في صحة الصلاة"])
    assert out["maybe_closed"] == ["ليه؟"]


def test_interdisciplinary_links_needs_two():
    assert A.interdisciplinary_links("المياه", ["علوم"])["ok"] is False
    assert A.interdisciplinary_links("المياه", ["علوم", "فقه"])["ok"] is True


def test_achievement_gallery_requires_consent():
    out = A.achievement_gallery([{"what": "بحث", "evidence": "ملف"},
                                 {"what": "رسم", "evidence": "صورة", "consent": True}])
    assert out["shown"] == ["رسم"]


def test_innovative_thinking_prompts():
    assert len(A.innovative_thinking("مشكلة الزحمة")["prompts"]) == 4


def test_enrichment_guide_depth():
    assert A.enrichment_guide("الفيزياء", "عميق")["ok"] is True
    assert A.enrichment_guide("الفيزياء", "مستحيل")["ok"] is False


def test_advanced_creative_writing():
    out = A.advanced_creative_writing("قصة قصيرة", ["١٠٠ كلمة"])
    assert out["constraints"] == ["١٠٠ كلمة"]


def test_junior_researcher_needs_sources():
    assert A.junior_researcher("سؤال")["ok"] is False
    out = A.junior_researcher("سؤال", ["كتاب"])
    assert "منفصل" in out["rule"]


def test_paper_invention():
    assert "goal" not in A.paper_invention(["ورق"])
    assert A.paper_invention(["ورق"], "مروحة")["ok"] is True


def test_science_competitions_checklist():
    out = A.science_competitions("روبوت")
    assert len(out["checklist"]) == 3 and "إعلان المسابقة" in out["rule"]


def test_visual_learning_path():
    assert A.visual_learning_path(["أ", "ب"])["path"][1]["step"] == 2


def test_easy_language_flags_long_words():
    out = A.easy_language("الاستصحاب", "استصحاب الحال عند عدم الدليل")
    assert out["ok"] is True
    assert A.easy_language("مصطلح")["ok"] is True


def test_careful_reading_checks():
    out = A.careful_reading("شروط الصلاة: النية والطهارة", ["النية", "الوقت"])
    assert out["found"] == ["النية"]


def test_sensory_alternatives():
    assert A.sensory_alternatives("بصر")["ok"] is True
    assert A.sensory_alternatives("تذوق")["ok"] is False


def test_whitespace_organizer_caps_three():
    out = A.whitespace_organizer(["أ", "ب", "ج", "د"])
    assert len(out["keep"]) == 3 and out["hidden"] == ["د"]


def test_alternative_interaction():
    assert A.alternative_interaction("صوت")["interaction"] == "أوامر صوتية"
    assert A.alternative_interaction("غريب")["ok"] is False


def test_specialist_support_refers():
    assert A.specialist_support("تشخيص")["refer"] is True


def test_activity_adaptation_keeps_goal():
    out = A.activity_adaptation("رسم", ["وقت قصير"])
    assert "الهدف ثابت" in out["rule"]


def test_alternative_expression_modes():
    assert A.alternative_expression(["رسم", "غناء"])["modes"] == ["رسم"]


def test_excellence_gate_needs_two_areas():
    assert A.excellence_gate({"دراسي": "امتياز"})["passed"] is False
    out = A.excellence_gate({"دراسي": "امتياز", "مهاري": "مشروع"})
    assert out["passed"] is True
