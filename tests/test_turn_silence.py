"""الدور مايخلصش بسكوت، وسطر الانتظار مش جزء من الإجابة.

١٨ ديسمبر ٢٠٢٦ — حملة القياس الحية على `38ed992`، ٥٠ عينة:

١. «إيه عملة اليابان؟» رجعت ٢٠٠ + `done` + نص فاضي ٤ مرات من ٢٥. الجواب كان
   في إطار `correction` والواجهة بترسم `delta` بس، فالطالب شاف شاشة فاضية.
٢. ١٧ من ٢٠ رد عن الكواكب بدأ بـ«لحظة واحدة، بدوّر على سعة وأرد عليك…»
   **جوه نص الإجابة**، لأن سطر الانتظار كان بيتنزّل كـ`delta`.
٣. «إعراب كلمة الطالب…» رجع ٢٨ حرف بس: «من معرفتي العامة، مش من كتبك»،
   لأن الوسم اتحط قبل الحكم و`terminal_refusal.cut` بيمسح اللي بعده.
"""

import pathlib
import re

from app.brain import terminal_refusal, turn_silence

API = pathlib.Path(__file__).resolve().parents[1] / "app" / "api.py"


def test_a_correction_before_any_text_also_streams_the_text():
    payload = {"correction": {"text": "الين هو عملة اليابان.", "struck": []}}
    out = turn_silence.fill(payload, streamed=False)
    assert out["delta"] == "الين هو عملة اليابان."


def test_a_frame_after_text_is_left_alone():
    payload = {"correction": {"text": "نص مصحح", "struck": []}}
    out = turn_silence.fill(payload, streamed=True)
    assert "delta" not in out


def test_a_delta_already_in_the_frame_is_not_overwritten():
    payload = {"delta": "نص", "correction": {"text": "نص تاني"}}
    out = turn_silence.fill(payload, streamed=False)
    assert out["delta"] == "نص"


def test_an_empty_correction_does_not_produce_a_fake_delta():
    payload = {"correction": {"text": "   ", "struck": []}}
    out = turn_silence.fill(payload, streamed=False)
    assert "delta" not in out


def test_a_turn_with_nothing_to_say_says_so():
    assert turn_silence.closing_line("") == turn_silence.SILENT_TURN_LINE
    assert turn_silence.closing_line("  ") == turn_silence.SILENT_TURN_LINE
    assert turn_silence.closing_line("الين") == "الين"


def test_the_wait_line_is_never_streamed_as_answer_text():
    """سطر الانتظار إطار `notice`، مش `delta` — أي مسار."""
    source = API.read_text(encoding="utf-8")
    offenders = re.findall(r"delta=[^\n]*WAIT_LINE[^\n]*", source)
    assert not offenders, f"سطر الانتظار بيتنزّل كنص إجابة: {offenders}"
    assert source.count("notice=") >= 4


def test_the_i3rab_verdict_survives_the_refusal_cut():
    verdict = "«الطالب» بعد فعل «جاء»: فاعل مرفوع، وعلامة رفعه الضمة الظاهرة على آخره."
    label = "من معرفتي العامة، مش من كتبك"
    # الترتيب القديم: الوسم الأول — الحكم كله بيتشال.
    old = label + ":\n\n" + verdict
    assert terminal_refusal.cut(old).strip() == label
    # الترتيب الحالي: الحكم إطار لوحده، والوسم إطار تاني.
    assert terminal_refusal.cut(verdict) == verdict
    assert terminal_refusal.cut(label).strip() == label


def test_two_blocks_are_separated():
    """The jammed replies the campaign found: «...النقدية.عملة اليابان...»."""
    a = "الاحتياطات النقدية."
    b = "عملة اليابان هي الين الياباني"
    assert turn_silence.separate(a, b, True) == "\n\n" + b
    c = "(الحكم من شكل الجملة؛ فمفيش صفحة.)"
    d = "من معرفتي العامة، مش من كتبك:"
    assert turn_silence.separate(c, d, True) == "\n\n" + d


def test_stream_fragments_are_not_separated():
    """Token fragments must glue: «ال» + «ين» is الين."""
    assert turn_silence.separate("ال", "ين", False) == "ين"
    assert turn_silence.separate("الين", " الياباني", False) == " الياباني"
    assert turn_silence.separate("", "أي نص", True) == "أي نص"


def test_a_full_stop_glued_to_the_next_letter_gets_a_space():
    from app.brain import reply_hygiene

    assert (reply_hygiene.space_sentence_boundaries("هو السهم.أسرع حيوان")
            == "هو السهم. أسرع حيوان")
    # نقطة عشرية مش نهاية جملة
    assert (reply_hygiene.space_sentence_boundaries("تبلغ 120.5 كيلومتر")
            == "تبلغ 120.5 كيلومتر")
    assert reply_hygiene.space_sentence_boundaries("عادي. كلام") == "عادي. كلام"


def test_a_sentence_boundary_across_two_frames_gets_a_space():
    """النقطة في آخر قطعة والكلمة في أول اللي بعدها: «السهم.» + «أسرع»."""
    assert turn_silence.separate("السهم.", "أسرع حيوان", False) == " أسرع حيوان"


def test_a_six_character_answer_is_not_a_finished_turn():
    assert turn_silence.too_short("إيه أسرع حيوان في العالم؟", "الفرس.")


def test_a_short_answer_to_a_short_question_is_fine():
    assert not turn_silence.too_short("إيه عاصمة كندا؟", "أوتاوا")
    assert not turn_silence.too_short("كام عدد الكواكب؟", "ثمانية")


def test_a_refusal_or_a_sourced_answer_is_not_cut_by_the_floor():
    assert not turn_silence.too_short("إيه أسرع حيوان؟", "مش قادر أتأكد")
    assert not turn_silence.too_short("إيه أسرع حيوان؟", "الفرس.", has_source=True)
    assert not turn_silence.too_short("إيه أسرع حيوان؟", "")


def test_a_world_fact_with_no_source_is_refused():
    assert turn_silence.needs_source("إيه أسرع حيوان في العالم؟", "general",
                                     has_grounding=False, is_numeric=False)


def test_irrelevant_hits_are_not_a_source():
    """«أسرع حيوان» بيرجّع ٣ مقاطع مالهاش علاقة، وanswer_mode بيقول general."""
    assert turn_silence.needs_source("إيه أسرع حيوان في العالم؟", "general",
                                     has_grounding=False, is_numeric=False)


def test_grounding_means_it_is_not_a_guess():
    assert not turn_silence.needs_source("إيه عاصمة كندا؟", "general",
                                         has_grounding=True, is_numeric=False)


def test_arithmetic_is_exempt_because_it_is_checkable():
    assert not turn_silence.needs_source("١٢٣ × ٤٥", "general", False, True)


def test_a_book_turn_is_not_touched_by_this_gate():
    assert not turn_silence.needs_source("شروط صحة الصلاة", "book", False, False)


def test_the_head_noun_is_the_last_content_word():
    from app.brain import rag_chat

    assert rag_chat.head_subject("شروط صحة الصلاة") == "صاله"
    assert rag_chat.head_subject("الفرق بين الحمض والقاعدة") == "قاعده"
    assert rag_chat.head_subject("قانون نيوتن الثاني") == "نيوتن"


def test_a_passage_about_the_modifiers_is_not_a_quote():
    from app.brain import rag_chat

    hits = [{"doc_id": "book-text:fiqh_1_1", "page": 74, "heading": "فقه",
             "body": "شروط صحة المطلق: البلوغ والعقل والاختيار، وحكم الطلاق "
                     "في الاستثناء بإلا وأخواتها.",
             "rank": 1.0, "source_name": "الفقه المالكي"}]
    assert rag_chat.nearest_quote("شروط صحة الصلاة", hits) == ""
    assert rag_chat.book_quote_answer("شروط صحة الصلاة", hits) == ""


def test_a_passage_about_the_head_noun_still_quotes():
    from app.brain import rag_chat

    hits = [{"doc_id": "book-text:fiqh_2_1", "page": 12, "heading": "فقه",
             "body": "شروط صحة الصلاة: الطهارة من الحدث والنجس، وستر العورة، "
                     "واستقبال القبلة، ودخول الوقت.",
             "rank": 1.0, "source_name": "الفقه المالكي"}]
    assert rag_chat.book_quote_answer("شروط صحة الصلاة", hits)


def test_the_head_noun_must_open_the_sentence():
    """«أركان الظهار: ... وشرطه: الإسلام» مش إجابة عن «أركان الإسلام»."""
    from app.brain import rag_chat

    hits = [{"doc_id": "book-text:fiqh_9_1", "page": 40, "heading": "فقه",
             "body": "أركان الظهار: أركان الظهار أربعة: مظاهر وهو الزوج "
                     "وشرطه: الإسلام، والتكليف، أخذا مما تقدم.",
             "rank": 1.0, "source_name": "الفقه المالكي"}]
    assert rag_chat.nearest_quote("ما هي أركان الإسلام؟", hits) == ""


def test_a_sentence_that_opens_with_the_head_noun_still_quotes():
    from app.brain import rag_chat

    hits = [{"doc_id": "book-text:phys_1_1", "page": 20, "heading": "فيزياء",
             "body": "طبقا لقانون أوم تتعين القيمة اللحظية للتيار من العلاقة "
                     "بين فرق الجهد والمقاومة في الدائرة الكهربية.",
             "rank": 1.0, "source_name": "الفيزياء"}]
    assert rag_chat.nearest_quote("قانون أوم", hits)


def test_a_stray_number_inside_a_sentence_is_not_quotable():
    from app.brain import text_quality

    assert not text_quality.usable(
        "يعين حجم حمض الويدروكوريك الممستهك عن نقطة لتادل والقاعدة 11258 المتفاعلين")
    # السنة ليها سياقها، والحساب في المسائل مش أثر مسح
    assert text_quality.usable(
        "دورة الصخور فى الطبيعة كان العالم جيمس هاتون فى عام 1785هو أول من ربط بين أنواع الصخور")
    assert text_quality.usable(
        "طبقا لقانون أوم تتعين القيمة اللحظية للتيار من العلاقة بين فرق الجهد والمقاومة")
