from kemet_ext import question_generators as G

TABLE = {"columns": ["العنصر", "الكتلة"], "units": ["g"], "rows": [["A", "10"], ["B", "14"]],
         "numeric_column": "الكتلة"}


def test_a_table_without_rows_is_insufficient():
    assert G.from_source_table({"columns": ["أ"], "rows": []})["insufficient"] is True


def test_a_table_becomes_json_with_units():
    out = G.from_source_table(TABLE)
    assert out["ok"] is True and out["data"]["units"] == ["g"]


def test_a_table_generates_a_value_and_a_comparison_draft():
    out = G.from_source_table(TABLE)
    assert len(out["drafts"]) == 2 and out["drafts"][1]["answer"] == 4.0


def test_a_table_without_a_numeric_column_is_insufficient():
    assert G.from_source_table({"columns": ["أ"], "rows": [["1"]]})["insufficient"] is True


def test_a_rule_with_fewer_than_two_conditions_is_insufficient():
    assert G.from_rule_conditions({"conditions": [{"text": "أ", "source_position": "١"}]})["insufficient"] is True


def test_a_condition_without_a_source_position_is_refused():
    out = G.from_rule_conditions({"conditions": [{"text": "أ"}, {"text": "ب", "source_position": "٢"}]})
    assert out["ok"] is False


def test_a_missing_condition_question_is_generated():
    out = G.from_rule_conditions({"conditions": [{"text": "النية", "source_position": "١"},
                                                 {"text": "الوقت", "source_position": "٢"}]})
    assert out["ok"] is True and out["answer"] == "النية" and len(out["options"]) == 2


def test_an_incomplete_solved_example_is_insufficient():
    assert G.from_solved_example({"givens": ["أ"], "steps": []})["insufficient"] is True


def test_a_solved_example_without_a_law_is_insufficient():
    out = G.from_solved_example({"givens": ["أ"], "steps": ["١"], "result": 5})
    assert out["insufficient"] is True


def test_a_solved_example_generates_three_questions():
    out = G.from_solved_example({"givens": ["أ"], "steps": ["١", "٢"], "result": 5,
                                 "law": "قانون أوم", "step_reason": "لأن المقاومة ثابتة"})
    assert out["ok"] is True and len(out["drafts"]) == 3


def test_an_example_without_a_step_reason_is_insufficient():
    out = G.from_solved_example({"givens": ["أ"], "steps": ["١"], "result": 5, "law": "ق"})
    assert out["insufficient"] is True


def test_too_few_errors_are_insufficient_for_distractors():
    assert G.distractors_from_errors([{"text": "خطأ", "cause": "لبس"}], "صح")["insufficient"] is True


def test_a_distractor_without_a_cause_is_refused():
    out = G.distractors_from_errors([{"text": "أ", "cause": "س"}, {"text": "ب"}], "صح")
    assert out["ok"] is False


def test_a_distractor_equal_to_the_key_is_refused():
    out = G.distractors_from_errors([{"text": "صح", "cause": "س"},
                                     {"text": "ب", "cause": "ص"}], "صح")
    assert out["ok"] is False


def test_valid_distractors_keep_their_causes():
    out = G.distractors_from_errors([{"text": "أ", "cause": "س"},
                                     {"text": "ب", "cause": "ص"}], "صح")
    assert out["ok"] is True and out["options"][0] == "صح" and len(out["causes"]) == 2


def test_a_case_exceeding_the_rule_conditions_is_refused():
    rule = {"conditions": [{"text": "النية"}, {"text": "الوقت"}]}
    out = G.constrained_case(rule, {"stated": ["النية"]}, "محرك قواعد")
    assert out["ok"] is False and out["missing"] == ["الوقت"]


def test_an_unverified_case_is_blocked():
    rule = {"conditions": [{"text": "النية"}]}
    out = G.constrained_case(rule, {"stated": ["النية"]}, "")
    assert out["blocked"] is True


def test_a_verified_constrained_case_passes():
    rule = {"conditions": [{"text": "النية"}]}
    out = G.constrained_case(rule, {"stated": ["النية"]}, "مراجع بشري")
    assert out["ok"] is True


def test_a_rule_without_conditions_is_insufficient():
    assert G.constrained_case({}, {}, "محرك قواعد")["insufficient"] is True


def test_a_witness_question_needs_two_sourced_witnesses():
    out = G.witness_rule_question({"text": "الرفع"}, [{"text": "أ", "source": "١", "correct": True}])
    assert out["insufficient"] is True


def test_a_witness_without_a_source_is_refused():
    out = G.witness_rule_question({"text": "ق"}, [{"text": "أ", "source": "١"},
                                                  {"text": "ب", "correct": True, "why": "س"}])
    assert out["ok"] is False


def test_two_correct_witnesses_are_refused():
    out = G.witness_rule_question({"text": "ق"}, [{"text": "أ", "source": "١", "correct": True},
                                                  {"text": "ب", "source": "٢", "correct": True}])
    assert out["ok"] is False


def test_a_witness_question_needs_a_justified_key():
    out = G.witness_rule_question({"text": "ق"}, [{"text": "أ", "source": "١"},
                                                  {"text": "ب", "source": "٢", "correct": True}])
    assert out["ok"] is False


def test_a_sound_witness_question_passes():
    out = G.witness_rule_question({"text": "ق"}, [{"text": "أ", "source": "١"},
                                                  {"text": "ب", "source": "٢", "correct": True,
                                                   "why": "لأنه نص صريح"}])
    assert out["ok"] is True and out["answer"] == "ب"


def test_a_problem_without_a_domain_is_insufficient():
    assert G.alternative_numbers({}, {"x": 2}, lambda v: 1)["insufficient"] is True


def test_a_value_outside_the_domain_is_refused():
    out = G.alternative_numbers({"domain": {"m": (1, 10)}}, {"m": 50}, lambda v: v["m"])
    assert out["ok"] is False and "m" in out["out_of_range"]


def test_an_in_range_value_is_solved():
    out = G.alternative_numbers({"domain": {"m": (1, 10)}}, {"m": 5}, lambda v: v["m"] * 2)
    assert out["ok"] is True and out["answer"] == 10


def test_a_graph_with_too_few_points_is_insufficient():
    assert G.graph_questions({"points": [{"x": 1, "y": 2}]})["insufficient"] is True


def test_a_graph_reports_the_direction_and_a_point_question():
    out = G.graph_questions({"axes": {"x": "الزمن", "y": "المسافة"},
                             "points": [{"x": 2, "y": 8}, {"x": 1, "y": 4}]})
    assert out["ok"] is True and out["direction"] == "تزايد"
    assert out["drafts"][0]["answer"] == 4


def test_a_counter_condition_on_an_unlisted_condition_is_insufficient():
    out = G.counter_condition({"conditions": [{"text": "النية"}]}, {"condition": "الوقت"})
    assert out["insufficient"] is True


def test_a_counter_condition_without_a_basis_is_blocked():
    out = G.counter_condition({"conditions": [{"text": "النية"}]},
                              {"condition": "النية", "answer": "باطل"})
    assert out["blocked"] is True


def test_a_counter_condition_from_the_source_passes():
    out = G.counter_condition({"conditions": [{"text": "النية"}]},
                              {"condition": "النية", "answer": "باطل", "basis": "المصدر"})
    assert out["ok"] is True and "النية" in out["stem"]


def test_a_draft_without_checks_cannot_be_used():
    out = G.approval_gate({"stem": "س"})
    assert out["ok"] is False and out["usable"] is False and out["status"] == "draft"


def test_a_fully_checked_draft_is_approved():
    out = G.approval_gate({"source_verified": True, "solution_verified": True,
                           "human_reviewed": True})
    assert out["ok"] is True and out["usable"] is True


def test_an_answer_without_proof_is_refused():
    assert G.proof_log({"answer": "جائز"})["ok"] is False


def test_a_source_excerpt_is_enough_proof():
    assert G.proof_log({"source_excerpt": "نص"})["ok"] is True


def test_a_computation_needs_a_reproduce_command():
    assert G.proof_log({"computation": "x+1"})["ok"] is False


def test_a_reproducible_computation_passes():
    assert G.proof_log({"computation": "x+1", "reproduce_command": "python calc.py"})["ok"] is True


def test_a_record_without_a_template_version_cannot_be_reproduced():
    assert G.reproducibility({"inputs": {"a": 1}, "source_digest": "d"})["ok"] is False


def test_a_complete_record_has_a_reproduce_command():
    out = G.reproducibility({"template_version": "3", "inputs": {"a": 1}, "source_digest": "abc"})
    assert out["ok"] is True and "kemet-gen" in out["command"]


def test_reproducing_an_approved_question_does_not_overwrite_it():
    record = {"template_version": "3", "inputs": {"a": 1}, "source_digest": "abc",
              "status": "approved"}
    out = G.reproduce(record, lambda inputs: {"draft": True})
    assert out["ok"] is True and out["overwrote"] is False


def test_reproducing_a_draft_replaces_it():
    record = {"template_version": "3", "inputs": {"a": 1}, "source_digest": "abc"}
    assert G.reproduce(record, lambda inputs: {"draft": True})["overwrote"] is True


def test_an_empty_source_makes_the_generator_refuse():
    out = G.anti_fabrication("", lambda text: {"invented": True})
    assert out["ok"] is True and out["refused"] is True


def test_a_generator_that_invents_content_fails_the_check():
    out = G.anti_fabrication("نص موجود", lambda text: {"invented": True})
    assert out["ok"] is False


def test_a_generator_working_from_a_real_source_passes():
    out = G.anti_fabrication("نص موجود", lambda text: {"stem": "س"})
    assert out["ok"] is True and out["refused"] is False
