from kemet_ext import learning_games as L


def test_team_quiz_scores_for_team_only():
    out = L.team_quiz(["أ", "ب"], ["س١"])
    assert "مفيش ترتيب أفراد" in out["rule"]
    assert L.team_quiz([], ["س"])["ok"] is False


def test_knowledge_path_needs_requirements_when_locked():
    assert L.knowledge_path("الباب الأول", False)["open"] is False
    assert L.knowledge_path("الباب الأول", False, ["مراجعة الدرس"])["open"] is False
    assert L.knowledge_path("الباب الأول", True)["open"] is True


def test_knowledge_auction_picks_highest():
    out = L.knowledge_auction([{"player": "أحمد", "points": 5},
                               {"player": "سارة", "points": 9}])
    assert out["winner"] == "سارة" and "للشرح" in out["rule"]


def test_proof_race_timing():
    out = L.proof_race(["خطوة ١", "خطوة ٢"], 60)
    assert out["per_step"] == 30.0
    assert L.proof_race(["خطوة"], 60)["ok"] is False


def test_surprise_box_rejects_out_of_curriculum():
    assert L.surprise_box(["عنصر"], False)["ok"] is False
    assert L.surprise_box(["عنصر"])["ok"] is True


def test_knowledge_detective_matches_clues():
    out = L.knowledge_detective(["يرفع المبتدأ", "المبتدأ"], "المبتدأ")
    assert out["matched"] == 2


def test_definition_duel_requires_choice_from_pair():
    assert L.definition_duel("أ", "ب", "ج")["ok"] is False
    assert L.definition_duel("أ", "ب", "أ")["ok"] is True


def test_role_play_needs_topic():
    assert L.role_play(["طالب", "معلم"])["ok"] is False
    assert L.role_play(["طالب"], "الطهارة")["ok"] is True


def test_silent_minute_minimum_time():
    assert L.silent_minute("الطهارة", 10)["ok"] is False
    out = L.silent_minute("الطهارة", 60)
    assert out["ok"] is True and "بلا كلام" in out["rule"]


def test_team_gate_closed_without_answers():
    assert L.team_gate([], "سؤال")["passed"] is False
    assert L.team_gate(["إجابة"], "سؤال")["passed"] is True


def test_concept_kingdom_flags_orphans():
    out = L.concept_kingdom(["أ", "ب", "ج"],
                            [{"from": "أ", "to": "ب", "relation": "يفسر"}])
    assert out["orphans"] == ["ج"]


def test_beat_your_record_compares_with_self():
    out = L.beat_your_record(10, 12)
    assert out["improved"] is True and "رقمك" in out["verdict"]


def test_rotating_leader_cycles():
    out = L.rotating_leader(["أ", "ب"], 4)
    assert [p["leader"] for p in out["plan"]] == ["أ", "ب", "أ", "ب"]


def test_discover_rule_without_rule_asks_for_guess():
    assert L.discover_rule(["مثال ١"])["ok"] is False
    out = L.discover_rule(["مثال ١", "مثال ٢"])
    assert out["ok"] is True and "rule" not in out


def test_multi_ending_mission_needs_two_choices():
    assert L.multi_ending_mission("سيناريو", [{"choice": "أ"}])["ok"] is False
    out = L.multi_ending_mission("سيناريو", [{"choice": "أ", "ending": "ن١"},
                                             {"choice": "ب", "ending": "ن٢"}])
    assert len(out["choices"]) == 2


def test_class_union_needs_two_classes():
    assert L.class_union(["فصل ١"])["ok"] is False
    assert L.class_union(["فصل ١", "فصل ٢"], "بحث")["ok"] is True


def test_missing_term_must_be_in_sentence():
    assert L.missing_term("المبتدأ مرفوع", "الخبر")["ok"] is False
    out = L.missing_term("المبتدأ مرفوع", "المبتدأ")
    assert out["prompt"] if False else out["sentence"].count("____") == 1


def test_library_rescue_reports_lost():
    out = L.library_rescue(["المغني"], ["المغني", "شرح ابن عقيل"])
    assert out["rescued"] == ["المغني"] and out["lost"] == ["شرح ابن عقيل"]


def test_hidden_teacher_rejects_answer_as_hint():
    assert L.hidden_teacher("ما هو المبتدأ؟", ["ما هو المبتدأ؟"])["ok"] is False
    assert L.hidden_teacher("ما هو المبتدأ؟", ["اسم مرفوع"])["ok"] is True


def test_general_knowledge_round():
    out = L.general_knowledge_round(["س١", "س٢"], ["جغرافيا"])
    assert out["ok"] is True and "بلا درجات" in out["rule"]
