from kemet_ext import english_conversation as C


def test_a_help_dialogue_corrects_and_shows_a_natural_reply():
    out = C.help_dialogue("السؤال عن مكان المحطة")
    assert out["correct_after"] is True and out["show_natural_reply"] is True


def test_a_help_dialogue_needs_a_situation():
    assert C.help_dialogue("")["ok"] is False


def test_first_meeting_asks_one_question_at_a_time():
    out = C.first_meeting("Where are you from?")
    assert out["one_at_a_time"] is True and out["follow_the_answer"] is True


def test_a_first_meeting_line_that_is_not_a_question_is_refused():
    assert C.first_meeting("I am Ahmed.")["ok"] is False


def test_first_meeting_can_start_without_a_question():
    assert C.first_meeting()["question"]


def test_short_replies_are_offered_in_three_lengths():
    out = C.short_reply_coach("How was your day?")
    assert out["grade_reply"] is True and len(out["offer_lengths"]) == 3


def test_short_reply_coaching_needs_a_question():
    assert C.short_reply_coach("")["ok"] is False


def test_asking_for_repetition_targets_two_skills():
    out = C.ask_for_repetition("The lecture was postponed.", 3)
    assert out["targets"] == ["طلب التكرار", "طلب التوضيح"] and out["forms"] == 3


def test_repetition_practice_needs_at_least_one_form():
    assert C.ask_for_repetition("جملة", 0)["ok"] is False


def test_describing_the_day_needs_two_answers():
    assert C.describe_day(["استيقظت"])["ok"] is False


def test_describing_the_day_links_the_answers():
    out = C.describe_day(["استيقظت مبكرًا", "ذاكرت"])
    assert out["link_into_short_text"] is True and len(out["answers"]) == 2


def test_class_clarification_keeps_the_student_asking():
    out = C.class_clarification("معنى كلمة concise")
    assert out["student_asks"] is True and out["teacher_role"] is True


def test_clarification_needs_a_target():
    assert C.class_clarification("")["ok"] is False


def test_the_follow_up_game_requires_a_question():
    out = C.follow_up_required("I studied English.", "And you?")
    assert out["requires_follow_up"] is True


def test_a_follow_up_that_is_not_a_question_is_refused():
    assert C.follow_up_required("I studied.", "You too.")["ok"] is False


def test_an_answer_with_a_reason_keeps_the_connector():
    out = C.answer_with_reason("I prefer tea", "it is lighter", "because")
    assert out["reason_required"] is True and out["connector"] == "because"


def test_answering_with_a_reason_needs_an_answer():
    assert C.answer_with_reason("", "سبب")["ok"] is False


def test_exam_and_daily_registers_are_both_valid():
    out = C.exam_vs_life("طلب المساعدة", "I would be grateful for your assistance.",
                         "Can you help me?")
    assert out["neither_wrong"] is True and out["registers"] == ["امتحاني", "محادثي"]


def test_identical_register_forms_are_refused():
    assert C.exam_vs_life("موقف", "same", "same")["ok"] is False


def test_natural_wording_explains_what_changed():
    out = C.natural_not_bookish("I am going to the market.", "I'm heading to the market.")
    assert out["explain_change"] is True


def test_unchanged_wording_is_refused():
    assert C.natural_not_bookish("same", "same")["ok"] is False


def test_the_no_translation_round_allows_explanation_afterwards():
    out = C.no_translation_round(4)
    assert out["translation_during"] is False and out["allow_explanation_after"] is True


def test_a_round_needs_at_least_one_turn():
    assert C.no_translation_round(0)["ok"] is False


def test_the_bridge_needs_a_lesson_and_expressions():
    out = C.book_to_conversation("Unit 3", ["would you mind", "I'd rather"])
    assert out["compare_school_and_daily"] is True and len(out["expressions"]) == 2


def test_the_bridge_needs_expressions():
    assert C.book_to_conversation("Unit 3", [])["ok"] is False
