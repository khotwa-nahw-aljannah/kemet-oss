from kemet_ext import data_diet as D


def test_usage_is_averaged_per_command():
    out = D.data_usage_per_command([{"command": "سؤال", "kb": 2}, {"command": "سؤال", "kb": 4},
                                    {"command": "ملف", "kb": 40}])
    assert out["table"][0]["command"] == "سؤال" and out["table"][0]["avg_kb"] == 3.0


def test_the_heaviest_command_is_named():
    out = D.data_usage_per_command([{"command": "سؤال", "kb": 2}, {"command": "ملف", "kb": 40}])
    assert "ملف" in out["verdict"]


def test_no_usage_data_fails():
    assert D.data_usage_per_command([])["ok"] is False


def test_a_light_operation_gets_no_warning():
    out = D.warn_heavy(20, 100)
    assert out["warn"] is False


def test_a_heavy_operation_is_warned_before_running():
    out = D.warn_heavy(400, 100)
    assert out["warn"] is True and "تكمّل" in out["verdict"]


def test_invalid_sizes_are_refused():
    assert D.warn_heavy(-1, 100)["ok"] is False


def test_saver_mode_drops_greetings_and_footers():
    out = D.saver_mode("أهلاً بك\nالحكم: جائز\nلو محتاج أي حاجة تانية قولي")
    assert out["text"] == "الحكم: جائز" and out["saved_kb"] >= 0


def test_saver_mode_needs_text():
    assert D.saver_mode("")["ok"] is False


def test_boilerplate_is_stripped_and_listed():
    out = D.strip_boilerplate("مرحبًا، الحكم جائز، تحياتي")
    assert "مرحبًا" in out["removed"] and out["text"].startswith("الحكم")


def test_a_clean_text_has_no_boilerplate():
    assert D.strip_boilerplate("الحكم جائز")["removed"] == []


def test_an_empty_text_has_nothing_to_strip():
    assert D.strip_boilerplate("")["ok"] is False


def test_a_text_reply_needs_no_links():
    out = D.prefer_text_over_links("الشرح هنا", [])
    assert out["ok_to_send"] is True and out["links"] == []


def test_only_one_necessary_link_is_kept():
    out = D.prefer_text_over_links("شرح", ["a", "b", "c"])
    assert out["links"] == ["a"]


def test_a_links_only_reply_is_refused():
    out = D.prefer_text_over_links("", ["a"])
    assert out["ok_to_send"] is False


def test_an_empty_reply_and_no_links_fails():
    assert D.prefer_text_over_links("", [])["ok"] is False


def test_paragraphs_become_bullets():
    out = D.to_bullets("الحكم جائز. الشرط بيان الأجل. الدليل من السنة")
    assert out["count"] == 3 and out["text"].count("•") == 3


def test_bullets_report_an_honest_size_delta():
    # النقاط بتسرّع القراءة، مش بالضرورة بتوفّر بايتات
    out = D.to_bullets("كلمة " * 40 + ". نقطة تانية")
    assert "delta_kb" in out and out["count"] == 2


def test_an_empty_paragraph_set_fails():
    assert D.to_bullets("")["ok"] is False


def test_compression_keeps_the_terms():
    out = D.compress_keep_terms("في الواقع الحكم جائز بشرط بيان الأجل", ["بيان الأجل"])
    assert out["ok"] is True and "بيان الأجل" in out["text"]


def test_compression_that_loses_a_term_is_rejected():
    out = D.compress_keep_terms("الحكم جائز", ["بيان الأجل"])
    assert out["ok"] is False and out["lost_terms"] == ["بيان الأجل"]


def test_compression_without_terms_is_refused():
    assert D.compress_keep_terms("نص", [])["ok"] is False


def test_the_answer_comes_first_and_the_detail_waits():
    out = D.answer_then_detail("جائز", "تفصيل طويل " * 50)
    assert out["first"] == "جائز" and "فصّل" in out["prompt"]


def test_a_direct_answer_is_required():
    assert D.answer_then_detail("", "تفصيل")["ok"] is False


def test_the_question_text_is_not_repeated_in_the_reply():
    out = D.avoid_repeating_question("ما حكم بيع التقسيط بزيادة في السعر؟",
                                     "ما حكم بيع التقسيط بزيادة في السعر؟ الجواب: جائز")
    assert out["repeated"] is True and out["text"].startswith("سؤال")


def test_a_reply_without_the_question_is_left_alone():
    out = D.avoid_repeating_question("سؤال", "الجواب: جائز")
    assert out["repeated"] is False and out["text"] == "الجواب: جائز"


def test_question_and_reply_are_both_required():
    assert D.avoid_repeating_question("", "جواب")["ok"] is False


def test_an_image_is_sent_when_requested():
    assert D.needs_image("شرح", requested=True)["send"] is True


def test_an_image_is_sent_when_necessary():
    assert D.needs_image("رسم", necessary=True)["send"] is True


def test_a_plain_reply_skips_the_image():
    assert D.needs_image("شرح")["send"] is False


def test_a_heavy_image_gets_resize_advice():
    out = D.image_quality_advice(1200, 300)
    assert out["ok"] is True and "صغّرها" in out["advice"]


def test_a_light_image_needs_no_change():
    assert D.image_quality_advice(200, 300)["advice"] == "الحجم مناسب"


def test_an_invalid_image_size_fails():
    assert D.image_quality_advice(0)["ok"] is False


def test_the_background_policy_forbids_constant_work():
    rules = " ".join(D.background_policy()["rules"])
    assert "مفيش نبضات" in rules


def test_notifications_are_digested_into_one():
    out = D.group_notifications([{"urgent": False}, {"urgent": False}, {"urgent": True}])
    assert len(out["urgent"]) == 1 and out["digest_count"] == 2


def test_only_urgent_notifications_stay_separate():
    out = D.group_notifications([{"urgent": True}])
    assert out["digest"] == [] and "كله عاجل" in out["verdict"]


def test_no_notifications_fails():
    assert D.group_notifications([])["ok"] is False


def test_a_large_image_is_shrunk_to_the_practical_size():
    out = D.shrink_image(4000, 3000, 1600)
    assert out["resize"] is True and max(out["width"], out["height"]) == 1600


def test_a_small_image_is_left_alone():
    out = D.shrink_image(800, 600, 1600)
    assert out["resize"] is False


def test_invalid_dimensions_are_refused():
    assert D.shrink_image(0, 100)["ok"] is False


def test_the_study_power_mode_keeps_replies_short():
    assert D.study_power_mode()["settings"]["ردود"] == "قصيرة نصية"


def test_a_blurry_image_is_not_processed():
    out = D.check_image_quality({"blur_score": 0.8})
    assert out["process"] is False and any("مشوشة" in p for p in out["problems"])


def test_a_cropped_image_asks_for_a_retake():
    out = D.check_image_quality({"blur_score": 0.1, "cropped": True})
    assert out["process"] is False and "تاني" in out["ask"]


def test_a_clear_image_is_processed():
    assert D.check_image_quality({"blur_score": 0.1, "text_detected": True})["process"] is True


def test_missing_image_meta_fails():
    assert D.check_image_quality({})["ok"] is False


def test_optional_analyses_wait_for_a_request():
    out = D.defer_optional(["مقارنة", "إحصاء"], ["مقارنة"])
    assert out["now"] == ["مقارنة"] and out["later"] == ["إحصاء"]


def test_no_optional_extras_is_fine():
    out = D.defer_optional([], [])
    assert out["ok"] is True and out["now"] == []


def test_only_one_link_survives_the_policy():
    out = D.links_policy(["a", "b"])
    assert out["keep"] == ["a"] and out["dropped"] == 1


def test_no_links_is_a_valid_answer():
    assert D.links_policy([])["keep"] == []


def test_a_low_battery_turns_on_the_light_mode():
    out = D.low_battery_mode(12)
    assert out["light_mode"] is True and "الأسئلة والحوال" not in out["verdict"]


def test_a_healthy_battery_stays_normal():
    assert D.low_battery_mode(80)["light_mode"] is False


def test_an_invalid_battery_percentage_fails():
    assert D.low_battery_mode(120)["ok"] is False


def test_a_simple_question_gets_a_short_reply():
    assert D.size_reply("بسيط")["budget"] == 3


def test_a_long_reply_to_a_simple_question_is_refused():
    assert D.size_reply("بسيط", 8)["ok"] is False


def test_a_too_short_reply_to_a_compound_question_is_refused():
    assert D.size_reply("مركب", 2)["ok"] is False


def test_an_unknown_question_kind_fails():
    assert D.size_reply("غامض")["ok"] is False


def test_preferences_are_saved_and_merged():
    out = D.save_preferences({"saver": True}, {"battery": True})
    assert out["saved"] == {"battery": True, "saver": True}


def test_empty_preferences_fail():
    assert D.save_preferences({})["ok"] is False


def test_saved_preferences_are_applied():
    out = D.apply_preferences({"saver": True})
    assert out["applied"] == {"saver": True}


def test_no_saved_preferences_means_defaults():
    assert D.apply_preferences({})["applied"] == {}
