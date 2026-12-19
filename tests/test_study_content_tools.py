from kemet_ext import study_content_tools as S


def test_fill_blanks_masks_each_term_once():
    out = S.fill_blanks("الطهارة شرط لصحة الصلاة", ["الطهارة", "الصلاة"])
    assert out["ok"] is True
    assert out["prompt"].count("____") == 2


def test_fill_blanks_refuses_terms_not_in_statement():
    assert S.fill_blanks("نص بسيط", ["كلمة غريبة"])["ok"] is False
    assert S.fill_blanks("", ["x"])["ok"] is False


def test_teach_back_flags_missing_elements():
    out = S.teach_back("التيمم", "التيمم بديل عن الوضوء عند عدم الماء", ["التراب", "النية"])
    assert out["ok"] is True and out["clear"] is False
    assert out["missing"] == ["التراب", "النية"]


def test_teach_back_accepts_covering_explanation():
    out = S.teach_back("التيمم", "التراب والنية شرطان في التيمم عند فقد الماء", ["التراب", "النية"])
    assert out["clear"] is True


def test_teach_back_demands_explanation():
    assert S.teach_back("فكرة", "")["ok"] is False


def test_paragraph_ideas_requires_one_per_paragraph():
    assert S.paragraph_ideas(["أ", "ب"], ["فكرة"])["ok"] is False
    out = S.paragraph_ideas(["أ", "ب"], ["فكرة ١", "فكرة ٢"])
    assert out["ok"] is True and len(out["pairs"]) == 2


def test_unit_review_questions_covers_every_lesson():
    out = S.unit_review_questions("الوحدة الأولى", ["درس ١", "درس ٢", "درس ٣"], 2)
    assert out["ok"] is True and out["total"] == 6
    assert [p["lesson"] for p in out["plan"]] == ["درس ١", "درس ٢", "درس ٣"]


def test_unit_review_questions_needs_lessons():
    assert S.unit_review_questions("وحدة", [])["ok"] is False


def test_lessons_from_text_rejects_unsupported_lesson():
    out = S.lessons_from_text("الصبر مفتاح الفرج", ["الصبر مفتاح الفرج", "العجلة تنجح دايما"])
    assert out["ok"] is False and out["unsupported"] == ["العجلة تنجح دايما"]


def test_lessons_from_text_accepts_supported():
    out = S.lessons_from_text("الصبر مفتاح الفرج", ["الصبر مفتاح الفرج"])
    assert out["ok"] is True


def test_challenge_questions_deepen_not_enlarge():
    out = S.challenge_questions("القياس", ["ما حكم كذا؟"], "why")
    assert out["ok"] is True and out["items"][0]["challenge"].startswith("ليه")
    assert S.challenge_questions("القياس", ["سؤال"], "harder")["ok"] is False


def test_challenge_questions_needs_base_questions():
    assert S.challenge_questions("القياس", [])["ok"] is False


def test_term_etymology_unknown_without_source():
    out = S.term_etymology("الاستصحاب")
    assert out["ok"] is True and out["known"] is False


def test_term_etymology_reports_documented_origin():
    out = S.term_etymology("الاستصحاب", "استصحاب الحال", "المعجم الأصولي")
    assert out["known"] is True and "المعجم" in out["verdict"]


def test_idea_dialogue_rejects_long_turns():
    long_turn = " ".join(["كلمة"] * 40)
    assert S.idea_dialogue("فكرة", [long_turn])["ok"] is False
    assert S.idea_dialogue("فكرة", ["سؤال قصير؟", "رد قصير."])["ok"] is True


def test_note_methods_compare_maps_best_use():
    out = S.note_methods_compare(["نقاط", "خريطة ذهنية"])
    assert out["ok"] is True and out["rows"][1]["best_for"].startswith("علاقات")


def test_varied_activities_skips_used_modes():
    out = S.varied_activities("الطهارة", ["شرح", "أسئلة قصيرة"])
    assert out["next"] == "بطاقات"


def test_varied_activities_reports_exhaustion():
    out = S.varied_activities("الطهارة", list(S.MODES))
    assert out["exhausted"] is True


def test_speed_quiz_separates_time_from_correctness():
    out = S.speed_quiz(["س١", "س٢"], 10)
    assert out["budget_seconds"] == 20
    assert "منفصلين" in out["rule"]


def test_speed_quiz_validates_seconds_and_answers():
    assert S.speed_quiz(["س"], 0)["ok"] is False
    assert S.speed_quiz(["س١", "س٢"], 10, answers=["أ"])["ok"] is False


def test_session_close_needs_done_items():
    assert S.session_close([])["ok"] is False
    out = S.session_close(["حليت ٥ مسائل"], "أراجع الأخطاء", 25)
    assert out["ok"] is True and "أراجع الأخطاء" in out["verdict"]


def test_failure_analysis_points_at_first_divergence():
    out = S.failure_analysis(["خطوة ١", "خطوة ٢", "خطوة ٣"], 2)
    assert out["ok"] is True and out["first_wrong"] == "خطوة ٢"
    assert out["after"] == ["خطوة ٣"]


def test_failure_analysis_validates_step_number():
    assert S.failure_analysis(["خطوة"], 5)["ok"] is False
    assert S.failure_analysis([], 1)["ok"] is False


def test_reply_templates_lists_keys_and_returns_text():
    store = {"غياب": "أعتذر، مش هقدر أحضر النهاردة"}
    assert S.reply_templates(store)["keys"] == ["غياب"]
    assert S.reply_templates(store, "غياب")["text"].startswith("أعتذر")
    assert S.reply_templates(store, "غير موجود")["ok"] is False


def test_reply_templates_needs_templates():
    assert S.reply_templates([])["ok"] is False


def test_compare_phrasings_prefers_short_for_quick_answer():
    out = S.compare_phrasings("الحكم كذا", "الحكم كذا لأن الدليل كذا وكذا", "إجابة سريعة")
    assert out["pick"] == "الحكم كذا"


def test_compare_phrasings_prefers_detailed_for_explanation():
    out = S.compare_phrasings("الحكم كذا", "الحكم كذا لأن الدليل كذا وكذا", "شرح")
    assert out["pick"].startswith("الحكم كذا لأن")


def test_resume_after_break_starts_from_last_topic():
    out = S.resume_after_break("الفقه", "باب الطهارة", 10)
    assert out["ok"] is True and out["start"] == "باب الطهارة"
    assert out["mode"] == "مراجعة سريعة"


def test_resume_after_break_asks_for_last_topic():
    out = S.resume_after_break("الفقه", "", 3)
    assert out["ok"] is True and "آخر موضوع" in out["verdict"]


def test_source_list_dedupes_and_flags_missing_url():
    out = S.source_list([{"title": "كتاب", "url": "https://a"},
                         {"title": "كتاب", "url": "https://a"},
                         {"title": "مرجع بلا رابط"}])
    assert len(out["sources"]) == 2
    assert out["missing_url"] == ["مرجع بلا رابط"]


def test_holiday_plan_splits_into_blocks_with_rest():
    out = S.holiday_plan(5)
    assert out["ok"] is True and len(out["blocks"]) == 3
    assert "الإجازة جزء من الخطة" in out["rule"]
    assert S.holiday_plan(0)["ok"] is False


def test_notes_cleanup_proposes_archive_not_delete():
    out = S.notes_cleanup([{"title": "قديمة", "age_days": 60},
                           {"title": "حديثة", "age_days": 3}], 30)
    assert out["archive"] == ["قديمة"] and out["keep"] == ["حديثة"]
    assert "مفيش حذف" in out["rule"]


def test_monthly_goal_review_reports_remaining_days():
    out = S.monthly_goal_review("أخلص جزء عم", ["سورة النبأ"], 5)
    assert out["ok"] is True and out["days_left"] == 5
    assert out["next_step"] == "خطوة واحدة صغيرة"
    assert S.monthly_goal_review("", [])["ok"] is False
