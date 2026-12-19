"""The number guard: no figure in a reply that no source backs."""

from app.brain import grounding


def test_arabic_digits_normalise_to_ascii():
    assert grounding.numbers_in("تقريبًا ٤٩ جنيه") == {"49"}
    assert grounding.numbers_in("٥ ديسمبر") == {"5"}


def test_thousands_separator_is_ignored():
    assert grounding.numbers_in("1,200 جنيه") == {"1200"}
    assert grounding.numbers_in("1200 جنيه") == {"1200"}


def test_clock_time_splits_into_numbers():
    assert grounding.numbers_in("الساعة 12:05 ص") == {"12", "05"}


def test_invented_price_is_unsupported():
    sources = ["بكام اشتراك يوتيوب بريميوم؟"]
    reply = "يا أحمد، سعر الاشتراك الشهري في مصر تقريبًا 49 جنيه."
    assert grounding.unsupported_numbers(reply, sources) == ["49"]


def test_number_from_search_results_is_supported():
    sources = [
        "بكام اشتراك يوتيوب بريميوم؟",
        "- YouTube Premium price Egypt: 79 EGP per month (example.com)",
    ]
    reply = "الاشتراك في مصر 79 جنيه في الشهر."
    assert grounding.unsupported_numbers(reply, sources) == []


def test_number_from_memory_is_supported():
    sources = ["فاكرة أنا بذاكر إيه؟", "أنا بذاكر فيزياء كل يوم الساعة 8 بالليل"]
    reply = "بتذاكر فيزياء كل يوم الساعة 8 بالليل."
    assert grounding.unsupported_numbers(reply, sources) == []


def test_strip_drops_only_the_sentence_with_the_invented_number():
    sources = ["بكام اشتراك يوتيوب بريميوم؟"]
    reply = (
        "الاشتراك الشهري في مصر تقريبًا 49 جنيه. "
        "لو عايز السعر الرسمي بص على صفحة الاشتراك."
    )
    cleaned, removed = grounding.strip_unsupported(reply, sources)
    assert removed == ["49"]
    assert "49" not in cleaned
    assert "صفحة الاشتراك" in cleaned


def test_strip_returns_empty_when_every_sentence_is_ungrounded():
    sources = ["بكام اشتراك يوتيوب بريميوم؟"]
    reply = "سعر الاشتراك 49 جنيه، والسنوي 549 جنيه."
    cleaned, removed = grounding.strip_unsupported(reply, sources)
    assert cleaned == ""
    assert removed == ["49", "549"]


def test_supported_reply_survives_untouched():
    sources = ["إمتى ميعاد قطار القاهرة أسوان بكرة؟", "- أول قطار 12:05 ص (example.com)"]
    reply = "أول قطار بيطلع الساعة 12:05 ص."
    cleaned, removed = grounding.strip_unsupported(reply, sources)
    assert removed == []
    assert cleaned == reply


def test_a_price_written_as_a_word_is_the_same_claim():
    sources = ["بكام اشتراك يوتيوب بريميوم؟"]
    reply = "يا أحمد، الاشتراك الشهري خمسين جنيه في مصر."

    cleaned, removed = grounding.strip_unsupported_word_numbers(reply, sources)

    assert removed == ["خمسين"]
    assert cleaned == ""


def test_a_word_number_backed_by_digits_is_allowed():
    sources = ["بكام اشتراك يوتيوب بريميوم؟", "- YouTube Premium Egypt: 50 EGP monthly"]
    reply = "الاشتراك خمسين جنيه في الشهر."

    cleaned, removed = grounding.strip_unsupported_word_numbers(reply, sources)

    assert removed == []
    assert cleaned == reply


def test_the_same_word_in_his_own_message_is_allowed():
    sources = ["الاشتراك بـ خمسين جنيه؟"]
    reply = "أيوه، خمسين جنيه."

    _, removed = grounding.strip_unsupported_word_numbers(reply, sources)

    assert removed == []


def test_ordinary_speech_is_not_treated_as_a_number_claim():
    sources = ["عامل إيه؟"]
    reply = "تمام. واحد صاحبي قال لي نفس الكلام."

    cleaned, removed = grounding.strip_unsupported_word_numbers(reply, sources)

    assert removed == []
    assert cleaned == reply


def test_the_teens_are_covered():
    sources = ["امتحاني امتى؟"]
    reply = "امتحانك بعد تلاتاشر يوم."

    _, removed = grounding.strip_unsupported_word_numbers(reply, sources)

    assert removed == ["تلاتاشر"]
