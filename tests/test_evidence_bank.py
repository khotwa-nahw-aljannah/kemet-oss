from kemet_ext import evidence_bank as B


def test_claim_record_requires_reference_for_explicit_text():
    assert B.claim_record("الحكم كذا", "نص صريح")["ok"] is False
    out = B.claim_record("الحكم كذا", "نص صريح", "المغني ١/٢٠")
    assert out["strength"] == 3


def test_claim_record_rejects_unknown_isnad():
    assert B.claim_record("الحكم", "سمعت")["ok"] is False


def test_duplicate_unsupported_flags_repeat_without_source():
    out = B.duplicate_unsupported("التيمم بديل عن الوضوء",
                                 [{"claim": "التيمم بديل الوضوء عند فقد الماء"}])
    assert out["duplicate"] is True and out["has_source"] is False


def test_duplicate_unsupported_passes_new_claim():
    out = B.duplicate_unsupported("حكم صلاة الجمعة", [{"claim": "التيمم بديل الوضوء"}])
    assert out["duplicate"] is False


def test_opposing_claims_needs_context_for_both():
    assert B.opposing_claims({"claim": "أ"}, {"claim": "ب"})["ok"] is False
    out = B.opposing_claims({"claim": "أ", "context": "حالة الماء"},
                            {"claim": "ب", "context": "حالة العدم"})
    assert out["ok"] is True and "حالة الماء" in out["verdict"]


def test_isnad_strength_counts_missing_fields():
    out = B.isnad_strength({"source": "المغني", "explanation": "شرح", "distractors": ""})
    assert out["ok"] is True and out["missing"] == ["distractors"]
    assert out["score"] < 1.0


def test_retract_claim_archives_with_reason_and_date():
    out = B.retract_claim("الحكم", "خطأ في النقل", "2026-12-14")
    assert out["ok"] is True and out["count"] == 1
    assert "حذف" in out["rule"]
    assert B.retract_claim("الحكم", "سبب", "14/12")["ok"] is False


def test_bank_first_returns_documented_answer():
    out = B.bank_first("حكم التيمم عند فقد الماء",
                       [{"question": "حكم التيمم عند فقد الماء", "answer": "جائز"}])
    assert out["hit"] is True and out["answer"] == "جائز"


def test_bank_first_ignores_unapproved_match():
    out = B.bank_first("حكم التيمم عند فقد الماء",
                       [{"question": "حكم التيمم عند فقد الماء", "answer": "جائز",
                         "approved": False}])
    assert out["hit"] is True and out["approved"] is False


def test_bank_first_misses_then_external():
    assert B.bank_first("سؤال جديد تماما", [])["hit"] is False


def test_dedupe_bank_keeps_first_and_records_duplicate():
    out = B.dedupe_bank([{"question": "حكم التيمم عند فقد الماء"},
                         {"question": "حكم التيمم عند فقد الماء"},
                         {"question": "شروط صحة الصلاة"}])
    assert len(out["kept"]) == 2 and len(out["duplicates"]) == 1


def test_orphan_questions_lists_missing_fields():
    out = B.orphan_questions([{"question": "س١", "answer": "أ"},
                              {"question": "س٢"}])
    assert out["orphans"][0]["missing"] == ["reference"]
    assert out["orphans"][1]["missing"] == ["answer", "reference"]


def test_partial_maintenance_keeps_other_sections_reading():
    out = B.partial_maintenance("النحو", ["النحو", "الفقه", "البلاغة"])
    assert out["maintenance"] == ["النحو"] and "الفقه" in out["reading"]
    assert B.partial_maintenance("الفيزياء", ["النحو"])["ok"] is False


def test_text_layer_labels_motn_vs_hashiya():
    assert B.text_layer("متن", "النص")["label"] == "[متن]"
    assert B.text_layer("مجهول", "x")["ok"] is False


def test_diacritic_consistency_flags_mixed_endings():
    out = B.diacritic_consistency(["كتابٌ قلمٍ ورقةً"])
    assert out["inconsistent"]
    assert B.diacritic_consistency([])["ok"] is False


def test_exceptions_card_builds_card():
    out = B.exceptions_card("كل ماء طهور", ["ماء تغير طعمه"])
    assert "يستثنى منها" in out["card"]
    assert B.exceptions_card("قاعدة", [])["card"] is None


def test_memory_update_scenarios_require_change_and_cases():
    assert B.memory_update_scenarios("أ", "أ", ["حالة"])["ok"] is False
    assert B.memory_update_scenarios("أ", "ب", [])["ok"] is False
    assert B.memory_update_scenarios("أ", "ب", ["حالة"])["ok"] is True


def test_constraint_consistency_reports_violations_and_slow_locks():
    out = B.constraint_consistency([{"check": "fk", "violations": 2},
                                    {"check": "idx", "lock_wait_ms": 900}])
    assert len(out["violations"]) == 1 and len(out["slow_locks"]) == 1


def test_memory_conflict_prefers_current_question():
    out = B.memory_conflict(["عدد الأسئلة ٢٠"], ["عدد الأسئلة ١٥"])
    assert out["winner"] == "السؤال الحالي" and out["conflict"]


def test_memory_conflict_without_memory():
    assert B.memory_conflict(["معطى"], [])["conflict"] == []


def test_build_stability_flags_slowdown():
    out = B.build_stability([{"build": "b1", "seconds": 10},
                             {"build": "b2", "seconds": 15}])
    assert out["slower"] is True
    assert B.build_stability([])["ok"] is False
