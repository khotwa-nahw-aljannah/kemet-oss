from app.brain import quote_check


HITS = [
    {"page": 20, "body": "الوصال في الصوم حرام للنهي عنه، والدليل في الصحيحين."},
    {"page": 15, "body": "من وطئ ناسيًا لم يبطل صومه، وكذلك المكره."},
]


def test_numbering_starts_at_one():
    numbered = quote_check.number_sources(HITS)
    assert [item["marker"] for item in numbered] == ["[1]", "[2]"]


def test_clean_reply_passes():
    reply = "الوصال في الصوم حرام «الوصال في الصوم حرام للنهي عنه» [1]."
    assert quote_check.verify(reply, HITS) is None


def test_quote_not_in_chunk_is_stripped():
    reply = "قالوا إن الوصال مباح «الوصال في الصوم مباح بلا كراهة» [1]."
    result = quote_check.verify(reply, HITS)
    assert result is not None
    assert "[1]" not in result["text"]
    assert result["removed"][0]["reason"] == "النص المقتبس مش في المقطع"


def test_unknown_marker_is_stripped():
    result = quote_check.verify("كلام عادي خالص هنا [7].", HITS)
    assert result is not None
    assert "[7]" not in result["text"]
    assert result["removed"][0]["reason"] == "رقم مش موجود في المصادر"


def test_marker_without_quote_needs_matching_run():
    good = "من وطئ ناسيًا لم يبطل صومه [2]."
    assert quote_check.verify(good, HITS) is None
    bad = "الحج واجب على الفقير مرة في العمر [2]."
    result = quote_check.verify(bad, HITS)
    assert result is not None and "[2]" not in result["text"]


def test_normalisation_ignores_hamza_and_ta_marbuta():
    reply = "«الوصال في الصوم حرام للنهي عنه» [1]"
    assert quote_check.verify(reply, HITS) is None


def test_no_marker_means_no_work():
    assert quote_check.verify("رد من غير أي استشهاد.", HITS) is None


def test_number_word_not_in_the_source_is_struck():
    hits = [{"body": "والصلاة أربع ركعات في الحضر"}]
    fixed = quote_check.verify_numbers("الصلاة خمس ركعات. والزكاة معلومة.", hits)
    assert fixed is not None
    assert "خمس" not in fixed["text"]
    assert "والزكاة معلومة" in fixed["text"]
    assert fixed["numbers"] == ["خمس"]


def test_number_present_in_the_source_passes():
    hits = [{"body": "والصلاة أربع ركعات في الحضر"}]
    assert quote_check.verify_numbers("الصلاة أربع ركعات في الحضر.", hits) is None


def test_arabic_indic_digits_are_compared_as_numbers():
    hits = [{"body": "ومقدارها ٤٠ درهماً"}]
    assert quote_check.verify_numbers("ومقدارها ٤٠ درهماً.", hits) is None
    bad = quote_check.verify_numbers("ومقدارها ٤٥ درهماً.", hits)
    assert bad is not None and "٤٥" in bad["numbers"]


def test_ordinal_words_are_not_numbers():
    hits = [{"body": "الباب الأول في الطهارة"}]
    assert quote_check.verify_numbers("الباب الأول في الطهارة.", hits) is None


def test_no_sources_means_no_number_policing():
    assert quote_check.verify_numbers("الساعة ٣ والميعاد ٧.", []) is None


def test_long_sentence_loses_only_the_number():
    filler = "وهذا كلام طويل جدًا في الفقه " * 12
    hits = [{"body": "والصلاة أربع ركعات"}]
    fixed = quote_check.verify_numbers(filler + " ٩٩ ركعة " + filler, hits)
    assert fixed is not None
    assert "٩٩" not in fixed["text"]
    assert "وهذا كلام طويل" in fixed["text"]


def test_the_rag_guard_runs_quotes_then_numbers_in_one_pass():
    from app.api import _rag_corrections

    hits = [{"body": "والصلاة أربع ركعات في الحضر، والزكاة معلومة."}]
    reply = "الصلاة أربع ركعات [2]. والزكاة خمسة أجزاء."

    text, fixes = _rag_corrections(reply, hits)

    assert [fix["struck"] for fix in fixes] == [["[2]"], ["خمسة"]]
    assert "خمسة" not in text and "[2]" not in text
    assert "الصلاة أربع ركعات" in text


def test_the_rag_guard_says_nothing_when_the_reply_is_clean():
    from app.api import _rag_corrections

    hits = [{"body": "والصلاة أربع ركعات في الحضر"}]
    text, fixes = _rag_corrections("الصلاة أربع ركعات في الحضر.", hits)
    assert fixes == []
    assert text == "الصلاة أربع ركعات في الحضر."


def test_a_tool_answer_keeps_only_numbers_from_its_own_data():
    from app.brain.quote_check import tool_numbers_are_sourced

    ok = {"text": "USD = 48.512 EGP (تحديث 2026-12-15T10:00)",
          "base": "USD", "quote": "EGP", "rate": 48.512,
          "updated_at": "2026-12-15T10:00",
          "source": "https://open.er-api.com/v6/latest/USD"}
    assert tool_numbers_are_sourced(ok) == []

    bad = dict(ok, text="USD = 52.700 EGP (تحديث 2026-12-15T10:00)")
    assert tool_numbers_are_sourced(bad) == ["52.700"]


def test_weather_text_numbers_come_from_the_weather_payload():
    from app.brain.quote_check import tool_numbers_are_sourced

    good = {"text": "دمياط: 21.4° · صافي · رطوبة 63٪ · ريح 12.5 كم/س",
            "temperature_c": 21.4, "state": "صافي", "city": "دمياط",
            "humidity_pct": 63, "wind_kmh": 12.5}
    assert tool_numbers_are_sourced(good) == []

    invented = dict(good, text="دمياط: 27.9° · صافي · رطوبة 63٪ · ريح 12.5 كم/س")
    assert tool_numbers_are_sourced(invented) == ["27.9"]


def test_a_number_claimed_as_written_in_the_image_must_be_in_the_vision_text():
    from app.brain.quote_check import verify_image_numbers

    vision = "صورة سؤال: ٣٤ + ٢٨ = ؟"
    honest = "السؤال بيقول ٣٤ + ٢٨، والناتج ٦٢."
    assert verify_image_numbers(honest, vision) is None

    invented = "السؤال بيقول ٤٥ + ٢٨، والناتج ٧٣."
    fixed = verify_image_numbers(invented, vision)
    assert fixed is not None
    assert "٤٥" not in fixed["text"]
    assert "الناتج ٧٣" in fixed["text"]      # الحساب المحسوب مايتلمسش


def test_a_computed_number_is_not_policed_by_the_image_guard():
    from app.brain.quote_check import verify_image_numbers

    vision = "صورة فيها معادلة"
    assert verify_image_numbers("الحل ٩٩ لأن ٣٣ × ٣ = ٩٩.", vision) is None


def test_no_vision_text_means_no_image_policing():
    from app.brain.quote_check import verify_image_numbers

    assert verify_image_numbers("مكتوب ١٢٣ في الصورة", "") is None
