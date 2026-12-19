from kemet_ext import retrieval_stability as R


def test_verbal_cue():
    assert R.verbal_cue_dependence("النحو", "مرفوع")["dependent"] is True
    assert R.verbal_cue_dependence("النحو", "مرفوع", True)["dependent"] is False
    assert R.verbal_cue_dependence("", "مرفوع")["ok"] is False


def test_distraction_and_cue_variation():
    out = R.retrieval_after_distraction(0.9, 0.5)
    assert out["fragile"] is True and out["drop"] == 0.4
    assert R.retrieval_after_distraction(0.9, 0.85)["fragile"] is False
    assert R.retrieval_after_distraction(1.5, 0.5)["ok"] is False
    assert R.cue_variation("قرينة ١", "قرينة ٢", True)["flexible"] is True
    assert R.cue_variation("قرينة ١", "قرينة ٢", False)["flexible"] is False


def test_mid_unit_and_order():
    assert R.mid_unit_recall("الوحدة ١", 3, True)["pass"] is True
    assert R.mid_unit_recall("الوحدة ١", 0, True)["ok"] is False
    assert R.order_effect(["أ"], ["ب"], 0.9, 0.4)["order_bound"] is True
    assert R.order_effect(["أ"], ["ب"], 0.9, 0.85)["order_bound"] is False


def test_subject_switch():
    assert R.subject_switch("نحو", "فقه", 0.4)["penalty"] is True
    assert R.subject_switch("نحو", "نحو", 0.4)["switched"] is False
    assert R.subject_switch("", "فقه", 0.4)["ok"] is False


def test_isolated_info_and_warmup():
    assert R.isolated_info("معلومة", [])["fragile"] is True
    assert R.isolated_info("معلومة", ["ربط"])["fragile"] is False
    assert R.no_warmup_recall(10)["ok"] is True
    assert R.no_warmup_recall(60)["ok"] is False


def test_after_break_and_silent_reading():
    assert R.after_break(15, 0.3)["need_review"] is True
    assert R.after_break(15, 0.9)["need_review"] is False
    assert R.silent_reading_illusion(False, True)["illusion"] is True
    assert R.silent_reading_illusion(True, True)["illusion"] is False


def test_environment_and_links():
    assert R.environment_change("بيت", "مدرسة", True)["pass"] is True
    assert R.environment_change("بيت", "مدرسة", False)["pass"] is False
    assert R.environment_change("بيت", "بيت", True)["changed"] is False
    assert R.cross_unit_links("١", "٢", True)["pass"] is True
    assert R.cross_unit_links("١", "٢", False)["pass"] is False


def test_corrected_info_and_crowding():
    stuck = R.corrected_info("٥", "٦", True)
    assert stuck["stuck"] is True and "بطاقة" in stuck["drill"]
    assert R.corrected_info("٥", "٦", False)["stuck"] is False
    out = R.memory_crowding(["علم١", "علم٢", "علم٣", "علم٤"])
    assert out["crowded"] and out["count"] == 4
    assert R.memory_crowding([])["ok"] is False


def test_reexplain_and_saturation():
    assert R.after_reexplain(True, False)["pass"] is False
    assert R.after_reexplain(False, False)["ok"] is True
    assert R.saturation(4, 0.01)["saturated"] is True
    assert R.saturation(1, 0.3)["saturated"] is False
    assert R.saturation(-1, 0.3)["ok"] is False


def test_mock_test_and_audio():
    out = R.mock_test_reveals([{"topic": "نحو", "correct": False}, {"topic": "فقه", "correct": True}])
    assert out["weak"] == ["نحو"]
    assert R.mock_test_reveals([])["ok"] is False
    assert R.audio_repetition(True, False)["pass"] is False
    assert R.audio_repetition(True, True)["pass"] is True
    assert R.audio_repetition(False, False)["pass"] is False


def test_secondary_and_sessions():
    assert R.secondary_info(True, 0.3)["gap"] is True
    assert R.secondary_info(True, 0.9)["gap"] is False
    assert R.session_stability([0.9, 0.5])["stable"] is False
    assert R.session_stability([0.9, 0.85])["stable"] is True
    assert R.session_stability([0.9])["ok"] is False


def test_multitask_and_summary():
    assert R.multitask_recall(3, 0.4)["penalty"] is True
    assert R.multitask_recall(3, 0.9)["penalty"] is False
    lost = R.summary_completeness("العلم نور والجهل ظلام دامس", "العلم نور")
    assert lost["lost"] and lost["ok"] is False
    assert R.summary_completeness("العلم نور", "العلم نور")["ok"] is True


def test_mindmap_and_reorder():
    assert R.mindmap_recall(["أ", "ب"], ["أ"])["missing"] == ["ب"]
    assert R.mindmap_recall([], [])["ok"] is False
    assert R.reorder_stability(["أ", "ب"], ["ب", "أ"], True)["pass"] is True
    assert R.reorder_stability(["أ", "ب"], ["ج"], True)["ok"] is False


def test_comparison_speed_teaching():
    assert R.comparison_confusion([{"topic": "أ", "confused": True}])["ok"] is False
    assert R.comparison_confusion([{"topic": "أ"}])["ok"] is True
    assert R.comparison_confusion([])["ok"] is False
    assert R.old_knowledge_speed(5)["ok"] is True
    assert R.old_knowledge_speed(30)["ok"] is False
    assert R.after_teaching(False, False)["ok"] is True
    assert R.after_teaching(True, False)["pass"] is False


def test_interdependent_and_correction_and_representation():
    assert R.interdependent([{"item": "أ", "solid": True}])["ok"] is True
    assert R.interdependent([{"item": "أ", "solid": False}])["weak"] == ["أ"]
    assert R.correction_durability(True, False)["durable"] is False
    assert R.correction_durability(True, True)["durable"] is True
    assert R.representation_change("رسم", "جدول", True)["pass"] is True
    assert R.representation_change("رسم", "جدول", False)["pass"] is False
    assert R.representation_change("", "جدول", True)["ok"] is False
