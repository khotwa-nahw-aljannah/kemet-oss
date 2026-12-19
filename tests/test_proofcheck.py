from kemet_ext import proofcheck as p


# ---- 793
def test_one_root_when_two_are_wanted_is_caught():
    out = p.missing_solutions(["2"], ["2", "-2"])
    assert out["complete"] is False and out["missing"] == [-2]
    assert "1 من 2" in out["verdict"]


def test_all_roots_present_passes():
    assert p.missing_solutions(["2", "-2"], ["-2", "2"])["complete"] is True


def test_a_wrong_root_is_listed_as_extra():
    out = p.missing_solutions(["2", "-2", "5"], ["2", "-2"])
    assert out["extra"] == [5] and "زيادة" in out["verdict"]


# ---- 794
def test_the_first_unsupported_transition_is_named():
    out = p.first_unjustified([
        {"claim": "أ ب = أ ج", "basis": "معطى"},
        {"claim": "المثلث متساوي الساقين", "basis": ""},
    ])
    assert out["index"] == 1 and "قفزة غير مبررة" in out["verdict"]


def test_a_fully_supported_proof_passes():
    out = p.first_unjustified([{"claim": "س", "basis": "نظرية فيثاغورس"}])
    assert out["proven"] is True and out["index"] is None


# ---- 795
def test_assuming_what_you_must_prove_is_circular():
    out = p.circular_proof(
        [{"claim": "بما أن المثلث متساوي الساقين"}, {"claim": "إذن الزاويتين متساويتان"}],
        "المثلث متساوي الساقين")
    assert out["circular"] is True and out["index"] == 0
    assert "دايري" in out["verdict"]


def test_a_proof_that_does_not_assume_the_conclusion_passes():
    out = p.circular_proof([{"claim": "الضلعان متساويان بالمعطى"}], "المثلث متساوي الساقين")
    assert out["circular"] is False


# ---- 797
def test_a_balanced_equation_passes():
    assert p.chemical_check("2H2 + O2 -> 2H2O")["ok"] is True


def test_unbalanced_atoms_name_the_element():
    out = p.chemical_check("H2 + O2 -> H2O")
    assert out["ok"] is False and "O" in out["verdict"] and "فرق" in out["verdict"]


def test_a_fake_element_is_caught_before_counting():
    out = p.chemical_check("Xx2 + O2 -> Xx2O")
    assert out["stage"] == "صيغة" and "Xx2" in out["verdict"]


def test_a_dangling_plus_is_a_syntax_error_not_a_balance():
    out = p.chemical_check("2H2 + O2 -> 2H2O +")
    assert out["ok"] is False and "الطرف الأيمن" in out["verdict"]


def test_charge_must_balance_too():
    out = p.chemical_check("Fe -> Fe^2+")
    assert out["ok"] is False and "الشحنة" in out["verdict"]


def test_a_charged_equation_that_balances_passes():
    assert p.chemical_check("Fe + Cu^2+ -> Fe^2+ + Cu")["ok"] is True


# ---- 799
def test_a_right_law_with_a_wrongly_placed_value_is_caught():
    out = p.law_substitution("F=ma", {"F": "10 kg", "m": "2 kg", "a": "5 m/s2"},
                             {"F": "N", "m": "kg", "a": "m/s2"})
    assert out["bad_units"] == ["F"] and "التعويض غلط" in out["verdict"]


def test_a_missing_variable_is_reported():
    out = p.law_substitution("F=ma", {"F": "10 N", "m": "2 kg"},
                             {"F": "N", "m": "kg", "a": "m/s2"})
    assert out["missing"] == ["a"]


def test_a_clean_substitution_passes():
    out = p.law_substitution("F=ma", {"F": "10 N", "m": "2 kg", "a": "5 m/s2"},
                             {"F": "N", "m": "kg", "a": "m/s2"})
    assert out["bad_units"] == [] and out["missing"] == []


# ---- 800
def test_another_valid_method_is_accepted():
    out = p.accept_alternative("باستخدام القانون العام للمعادلة التربيعية", ["التحليل"],
                               result_ok=True)
    assert out["accepted"] is True and out["alternative"] is True


def test_a_different_method_with_a_wrong_result_is_not_accepted():
    out = p.accept_alternative("باستخدام الرسم البياني", ["التحليل"], result_ok=False)
    assert out["accepted"] is False


def test_the_known_method_is_recognised():
    out = p.accept_alternative("التحليل إلى عوامل", ["التحليل إلى عوامل"], result_ok=True)
    assert out["alternative"] is False


# ---- 801
def test_a_criterion_with_no_basis_blocks_the_deduction():
    out = p.require_basis("الترتيب الأبجدي", "احسب المساحة", "")
    assert out["allowed"] is False and "ممنوع الخصم" in out["verdict"]


def test_a_criterion_from_the_question_is_allowed():
    out = p.require_basis("الوحدة مطلوبة", "احسب السرعة بوحدة م/ث", "")
    assert out["allowed"] is True and out["source"] == "السؤال"


def test_the_rubric_can_be_the_basis():
    out = p.require_basis("ذكر الشرط", "", "مرجع التصحيح: ذكر الشرط إلزامي")
    assert out["allowed"] is True and out["source"] == "مرجع التصحيح"


def test_filter_drops_only_unsupported_criteria():
    out = p.filter_deductions(["الوحدة مطلوبة", "الترتيب الأبجدي"],
                              "احسب السرعة بوحدة م/ث")
    assert out["kept"] == ["الوحدة مطلوبة"] and len(out["dropped"]) == 1


# ---- 802
def test_full_marks_show_the_evidence_for_each_point():
    out = p.full_mark_card([{"point": "ذكر القانون", "quote": "F=ma", "reference": "ص ٤٢"}])
    assert out["count"] == 1 and "F=ma" in out["lines"][0] and "ص ٤٢" in out["lines"][0]


# ---- 803
def test_a_quote_that_is_not_in_the_answer_is_rejected():
    frozen = p.freeze_answer("الفاعل مرفوع دايماً")
    out = p.quote_in_answer(frozen, "الفاعل منصوب")
    assert out["found"] is False and "ممنوع يتعرض" in out["verdict"]


def test_a_quote_with_different_spacing_is_flagged_as_not_verbatim():
    frozen = p.freeze_answer("الفاعل   مرفوع")
    out = p.quote_in_answer(frozen, "الفاعل مرفوع")
    assert out["found"] is True and out["exact"] is False


def test_the_frozen_copy_has_a_fingerprint():
    frozen = p.freeze_answer("نص الطالب")
    assert len(frozen["sha256"]) == 64 and frozen["text"] == "نص الطالب"


def test_audit_reports_every_non_verbatim_quote():
    frozen = p.freeze_answer("السرعة ٥ م/ث")
    out = p.audit_quotes(frozen, ["السرعة 5 م/ث", "مفيش"])
    assert out["clean"] is False and len(out["bad"]) == 2


# ---- 804
def test_a_wrong_page_is_corrected_from_the_source():
    out = p.verify_page_ref("book.pdf", 4, "قانون نيوتن الثاني",
                            {4: "مقدمة", 9: "قانون نيوتن الثاني"})
    assert out["ok"] is False and out["actual_page"] == 9


def test_a_right_page_passes():
    out = p.verify_page_ref("book.pdf", 9, "قانون نيوتن الثاني",
                            {9: "قانون نيوتن الثاني"})
    assert out["ok"] is True


def test_a_page_that_does_not_exist_is_refused():
    out = p.verify_page_ref("book.pdf", 40, "أي نص", {9: "أي نص"})
    assert out["ok"] is False and "مش موجودة" in out["verdict"]


# ---- 805
def test_a_full_curriculum_stamp_is_proven():
    out = p.curriculum_stamp("الفيزياء", "٣", "٢٠٢٦", "abcdef123456")
    assert out["proven"] is True and "طبعة ٣" in out["line"]


def test_a_missing_edition_blocks_grading():
    out = p.curriculum_stamp("الفيزياء", "", "٢٠٢٦")
    assert out["proven"] is False and "الطبعة" in out["verdict"]


# ---- 796
def test_a_symbol_that_changes_meaning_mid_solution_is_caught():
    out = p.symbol_consistency({"v": "السرعة", "m": "الكتلة"},
                               [{"symbol": "v", "means": "السرعة", "step": 1},
                                {"symbol": "v", "means": "الكتلة", "step": 3}])
    assert out["consistent"] is False and out["conflicts"][0]["step"] == 3


def test_consistent_symbols_pass():
    out = p.symbol_consistency({"v": "السرعة"},
                               [{"symbol": "v", "means": "السرعة", "step": 1}])
    assert out["consistent"] is True


# ---- 798
def test_the_right_formula_with_the_wrong_state_keeps_the_formula_mark():
    out = p.state_score("H2O(g)", "سائل")
    assert out["symbol_ok"] is True and out["state_ok"] is False
    assert out["score"] == 1.0 and out["of"] == 1.25


def test_a_missing_state_is_named():
    assert "من غير حالة" in p.state_score("H2O", "سائل")["verdict"]


def test_a_matching_state_passes():
    assert p.state_score("H2O(aq)", "محلول مائي")["state_ok"] is True
