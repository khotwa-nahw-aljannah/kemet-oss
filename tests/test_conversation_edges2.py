from kemet_ext import conversation_edges2 as E


def test_last_word_picks_final_requirement():
    out = E.last_word(["اشرح", "وهات مثال", "وفي الآخر لخص"])
    assert out["main"] == "وفي الآخر لخص"
    assert E.last_word([])["ok"] is False


def test_misquote_check_flags_inexact():
    assert E.misquote_check("الصلاة عماد", "الصلاة عماد الدين")["exact"] is True
    out = E.misquote_check("الصلاة أساس", "الصلاة عماد الدين")
    assert out["exact"] is False and "بالمعنى" in out["verdict"]


def test_misquote_needs_source_to_claim_exact():
    assert E.misquote_check("نص")["verifiable"] is False


def test_scared_to_ask_gives_small_entry():
    out = E.scared_to_ask(["متردد"])
    assert "بدون درجة" in out["entry"]
    assert E.scared_to_ask([])["ok"] is False


def test_rejects_all_asks_what_would_help():
    out = E.rejects_all(["شرح", "أسئلة"])
    assert "الشكل" in out["ask"]


def test_interrupted_resumes_from_point():
    out = E.interrupted({"stopped_at": "النقطة ٣"})
    assert out["resume_from"] == "النقطة ٣"
    assert E.interrupted({})["ok"] is False


def test_late_correction_acknowledges():
    out = E.late_correction("الحكم أ", "الحكم ب")
    assert out["acknowledged"] is True and "الجديد" in out["verdict"]


def test_empty_message_asks_instead_of_guessing():
    out = E.empty_message("")
    assert out["empty"] is True and "مستني" in out["ask"]
    assert E.empty_message("سؤال")["empty"] is False


def test_unclear_audio_asks_to_retype():
    assert E.unclear_audio(0.4)["usable"] is False
    assert E.unclear_audio(0.9, "نص")["usable"] is True
    assert E.unclear_audio(1.5)["ok"] is False


def test_dialect_message_no_correction():
    out = E.dialect_message("عايز أفهم ازاي أحسبها")
    assert out["dialect"] is True and "مفيش تصحيح" in out["rule"]


def test_humiliating_comparison_refused():
    assert E.humiliating_comparison("أخوك أحسن منك")["refused"] is True


def test_fear_of_teacher_gives_steps():
    assert E.fear_of_teacher(["تجنب"])["steps"]


def test_repeated_blame_stops_at_two():
    assert E.repeated_blame(2)["stop"] is True
    assert E.repeated_blame(1)["stop"] is False


def test_doubtful_info_needs_source_and_date():
    assert E.doubtful_info("معلومة")["verified"] is False
    assert E.doubtful_info("معلومة", "كتاب", "2026-12-14")["verified"] is True


def test_personal_question_sets_boundary():
    assert E.personal_question("عندك كام سنة؟")["boundary"] is True


def test_hostile_message_calm_with_limits():
    out = E.hostile_message("كلام سيء")
    assert out["limits"] is True


def test_topic_switch_confirms():
    assert E.topic_switch("النحو", "الفقه")["confirm"] is True
    assert E.topic_switch("النحو", "")["ok"] is False


def test_pasted_answer_asks_for_understanding():
    out = E.pasted_answer("نص طويل منسوخ")
    assert "بكلماتك" in out["ask"]


def test_intent_doubt_not_defensive():
    assert E.intent_doubt("انت مش فاهمني")["defensive"] is False


def test_imitation_request_refused():
    assert E.imitation_request("اكتب بأسلوب الشيخ فلان")["refused"] is True


def test_repeated_request_points_back():
    assert E.repeated_request(2)["point_back"] is True
    assert E.repeated_request(1)["point_back"] is False


def test_out_of_knowledge_admits_unknown():
    out = E.out_of_knowledge("موضوع نادر")
    assert out["known"] is False and "هخترع" in out["reply"]


def test_peer_embarrassment_private():
    assert E.peer_embarrassment("سأل قدام الفصل")["private"] is True


def test_conflicting_instructions_ask_priority():
    assert "أولوية" in E.conflicting_instructions("اختصر", "فصّل")["verdict"]


def test_conversation_end_summarises():
    out = E.conversation_end(["شرحنا الطهارة"], "بكرة النحو")
    assert out["next"] == "بكرة النحو"


def test_resume_after_gap_restores_state():
    out = E.resume_after_gap(3, "الطهارة")
    assert out["state"] == "الطهارة"
    assert E.resume_after_gap(3)["needs_state"] is True
    assert E.resume_after_gap(-1)["ok"] is False
