from kemet_ext import grading_evidence as g


# ---- 806
def test_a_quote_from_another_chapter_is_refused():
    out = g.citation_scope({"subject": "فيزياء", "chapter": "الباب ٣"},
                           {"subject": "فيزياء", "chapter": "الباب ٥"})
    assert out["ok"] is False and "محتوى مجاور" in out["verdict"]


def test_a_quote_from_another_subject_is_refused():
    out = g.citation_scope({"subject": "كيمياء", "chapter": "الباب ٣"},
                           {"subject": "فيزياء", "chapter": "الباب ٣"})
    assert out["ok"] is False and "كيمياء" in out["verdict"]


def test_a_quote_in_scope_passes():
    out = g.citation_scope({"subject": "فيزياء", "chapter": "الباب ٣"},
                           {"subject": "فيزياء", "chapter": "الباب ٣"})
    assert out["ok"] is True


def test_an_anonymous_quote_is_not_evidence():
    assert g.citation_scope({"chapter": ""}, {"chapter": "الباب ٣"})["ok"] is False


# ---- 807
def test_book_text_and_commentary_live_in_separate_fields():
    out = g.evidence_block("الفاعل مرفوع", "يعني علامته الضمة", "ص ١٢")
    assert out["book"] == "الفاعل مرفوع" and out["commentary"] == "يعني علامته الضمة"
    assert out["lines"][1].startswith(g.COMMENTARY_TAG)


def test_commentary_hidden_inside_the_quote_is_flagged():
    out = g.evidence_block("الفاعل مرفوع كلامي", "كلامي")
    assert out["separated"] is False and "متخلّط" in out["verdict"]


# ---- 808
def test_a_cut_quote_is_widened_to_its_neighbours():
    out = g.complete_quote("القاعدة كذا. الطالب يجيب كذا. نهاية الفقرة.", "الطالب يجيب كذا")
    assert out["cut"] is True and "القاعدة كذا" in out["expanded"]


def test_an_exception_beside_the_quote_is_surfaced():
    out = g.complete_quote("الجملة الأولى. الجملة التانية. الثالثة. الرابعة إلا لو كان كذا.",
                           "الجملة التانية")
    assert out["has_exception"] is True and "إلا" in out["exceptions"]
    assert "استثناء" in out["verdict"]


def test_a_quote_not_in_the_paragraph_is_refused():
    out = g.complete_quote("نص الفقرة", "حاجة تانية")
    assert out["cut"] is True and "مش جزء من الفقرة" in out["verdict"]


# ---- 809
def test_an_explicit_text_basis_is_labelled():
    out = g.label_basis("ينص الكتاب على أن الفاعل مرفوع")
    assert out["kind"] == "نص صريح" and out["explicit"] is True


def test_inference_is_not_presented_as_explicit_text():
    out = g.label_basis("إذن الفاعل مرفوع")
    assert out["kind"] == "استنتاج" and out["explicit"] is False


def test_claiming_explicit_text_without_a_quote_is_refused():
    out = g.label_basis("الفاعل مرفوع", kind="نص صريح")
    assert out["kind"] == "استنتاج" and "مفيش نص منقول" in out["verdict"]


def test_an_applied_rule_is_its_own_kind():
    assert g.basis_kind("قاعدة التصحيح: الوحدة نصف درجة") == "قاعدة تطبيقية"


# ---- 810
def test_an_official_key_can_grade_decisively():
    out = g.key_authority("وزارة التربية", "رسمي")
    assert out["decisive"] is True and out["weight"] == 1.0


def test_a_generated_key_is_labelled_and_not_decisive():
    out = g.key_authority("كيميت", "مولّد")
    assert out["decisive"] is False and "مش حاسم" in out["verdict"]
    assert out["label"] == "نموذج مولّد"


def test_an_unknown_key_kind_blocks_grading():
    out = g.key_authority("مصدر مجهول", "حدس")
    assert out["known"] is False and out["decisive"] is False


# ---- 811
def test_a_key_gets_a_version_and_a_fingerprint():
    stamp = g.stamp_key("نموذج التصحيح", 3)
    assert stamp["version"] == "3" and len(stamp["sha256"]) == 64


def test_a_change_is_recorded_against_the_previous_version():
    first = g.record_change([], g.stamp_key("أ", 1), note="أول نسخة")
    second = g.record_change(first["history"], g.stamp_key("ب", 2), note="اتغير وزن الوحدة")
    assert len(second["history"]) == 2 and "من إصدار 1 لإصدار 2" in second["verdict"]


# ---- 812
def test_the_two_versions_are_compared_on_added_removed_and_reweighted():
    out = g.diff_versions([{"name": "الوحدة", "weight": 1}],
                          [{"name": "الوحدة", "weight": 2}, {"name": "التعليل", "weight": 1}])
    assert out["added"] == ["التعليل"]
    assert out["reweighted"] == [{"name": "الوحدة", "from": 1, "to": 2}]
    assert "وزنه اتغير" in out["verdict"]


def test_identical_versions_show_no_difference():
    out = g.diff_versions([{"name": "أ", "weight": 1}], [{"name": "أ", "weight": 1}])
    assert out["changed"] is False


# ---- 813
def test_a_weight_without_a_source_is_called_training_distribution():
    out = g.weight_evidence([{"name": "الوحدة", "weight": 1},
                             {"name": "التعليل", "weight": 2, "source": "ص ٤٢"}])
    assert out["unproven"] == ["الوحدة"] and "توزيع تدريبي" in out["verdict"]


def test_all_weights_sourced_passes():
    out = g.weight_evidence([{"name": "أ", "weight": 1, "source": "ص ١"}])
    assert out["unproven"] == []


# ---- 814
def test_a_decision_with_thin_evidence_becomes_undecided():
    out = g.evidence_gate([{"item": "التعليل", "evidence": ["سطر واحد"]}])
    assert out["decided"] is False and out["score"] is None
    assert "غير محسوم" in out["verdict"]


def test_enough_evidence_lets_the_decision_stand():
    out = g.evidence_gate([{"item": "أ", "evidence": [1, 2]}])
    assert out["decided"] is True


# ---- 815
def test_the_same_reference_cannot_prove_both_sides():
    out = g.evidence_consistency(["ص ٤٢"], ["ص ٤٢"])
    assert out["consistent"] is False and out["shared"] == ["ص ٤٢"]


def test_separate_evidence_for_each_side_passes():
    assert g.evidence_consistency(["ص ٤٢"], ["ص ٤٣"])["consistent"] is True


# ---- 816
def test_confidence_is_shown_beside_the_item_not_instead_of_the_score():
    out = g.confidence_rows([{"item": "أ", "score": 1.0, "confidence": 0.9},
                             {"item": "ب", "score": 0.0, "confidence": 0.2}])
    assert out["rows"][0]["score"] == 1.0 and out["rows"][0]["label"] == "عالية"
    assert out["low"] == ["ب"]


# ---- 817
def test_a_decisive_call_below_the_confidence_threshold_is_held():
    out = g.confidence_gate(0.55, 0.7, decisive=True)
    assert out["allowed"] is False and "موقوف" in out["verdict"]


def test_a_confident_call_passes():
    assert g.confidence_gate(0.95, 0.7)["allowed"] is True


def test_a_non_decisive_note_can_pass_at_low_confidence():
    assert g.confidence_gate(0.4, 0.7, decisive=False)["allowed"] is True


# ---- 818
def test_items_that_could_flip_the_result_are_rechecked():
    out = g.near_threshold([{"item": "أ", "score": 4, "max": 5},
                            {"item": "ب", "score": 4, "max": 5}], 8.5)
    assert out["near"] is True and len(out["flippable"]) == 2


def test_a_far_result_needs_no_recheck():
    out = g.near_threshold([{"item": "أ", "score": 9, "max": 10}], 5.0)
    assert out["near"] is False


# ---- 819
def test_two_graders_disagreeing_blocks_the_announcement():
    out = g.two_graders({"أ": 1, "ب": 0}, {"أ": 1, "ب": 1})
    assert out["agree"] is False and out["disagreements"] == ["ب"]


def test_agreeing_graders_pass():
    assert g.two_graders({"أ": 1}, {"أ": 1})["agree"] is True


# ---- 820
def test_the_reason_for_a_disagreement_is_named():
    out = g.explain_disagreement({"أ": 1}, {"أ": 0}, {"أ": "فهم السؤال"})
    assert out["causes"] == ["فهم السؤال"] and out["rows"][0]["cause"] == "فهم السؤال"


def test_an_unexplained_disagreement_defaults_to_wording():
    out = g.explain_disagreement({"أ": 1}, {"أ": 0})
    assert out["causes"] == ["تقدير الصياغة"]


# ---- 821
def test_only_items_with_a_fixed_rule_are_deterministic():
    out = g.deterministic_rules([{"name": "الوحدة", "rule": "لو مفيش وحدة اخصم ٠.٢٥"},
                                 {"name": "جودة الشرح"}])
    assert len(out["fixed"]) == 1 and len(out["judged"]) == 1
    assert "قاعدة حتمية" in out["verdict"] and "يحتاج تفسير" in out["verdict"]
