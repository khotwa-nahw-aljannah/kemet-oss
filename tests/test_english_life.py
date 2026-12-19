from kemet_ext import english_life as E


def test_personal_example():
    assert E.personal_example("apple")["ok"] is False
    assert E.personal_example("apple", "I ate an apple")["ok"] is True
    assert E.personal_example("")["ok"] is False


def test_formality():
    assert E.formality_balance("Furthermore, I agree", "حوار يومي")["ok"] is False
    assert E.formality_balance("gonna go", "رسالة رسمية")["ok"] is False
    assert E.formality_balance("I agree with you", "دردشة")["ok"] is True


def test_english_definition():
    assert E.english_definition("book")["ok"] is False
    assert E.english_definition("book", "a set of pages")["ok"] is True
    assert E.english_definition("book", "an extraordinarily complicated thing", simple=True)["ok"] is False


def test_phone_and_shopping():
    assert E.phone_call_style(["hello", "could i speak", "hold on", "goodbye"])["ok"] is True
    assert E.phone_call_style(["hello"])["missing"]
    assert E.phone_call_style([])["ok"] is False
    assert E.shopping_dialogue(["how much", "what size", "can i pay"])["ok"] is True
    assert E.shopping_dialogue(["how much"])["missing"]


def test_clarify_and_appointment():
    assert E.clarify_misunderstanding("فهم غلط")["ok"] is False
    assert E.clarify_misunderstanding("فهم غلط", "المقصود كذا")["ok"] is True
    assert E.appointment_phrases("حجز")["phrase"].startswith("I'd like to book")
    assert E.appointment_phrases("غير معروف")["ok"] is False


def test_alternatives_and_long_sentence():
    assert E.alternative_sentences("I think", ["In my view"])["ok"] is True
    assert E.alternative_sentences("I think", ["I think"])["ok"] is False
    assert E.long_sentence_check("جملة", 1)["ok"] is True
    assert E.long_sentence_check("جملة", 4)["ok"] is False


def test_openings_and_closings():
    assert E.opening_sentence_check("افتتاحية", "موضوع", True)["ok"] is True
    assert E.opening_sentence_check("افتتاحية", "موضوع", False)["ok"] is False
    assert E.closing_sentence_check("خاتمة", "فكرة", True)["ok"] is True
    assert E.closing_sentence_check("خاتمة", "فكرة", False)["ok"] is False
    assert E.simplicity_check("نص", 0)["ok"] is True
    assert E.simplicity_check("نص", 3)["ok"] is False


def test_certainty_and_audience():
    assert E.certainty_level("مؤكد", "مؤكد")["ok"] is True
    assert E.certainty_level("محتمل", "مؤكد")["ok"] is False
    assert E.certainty_level("غامض", "مؤكد")["ok"] is False
    assert E.audience_translation("نص", "رسمي", True)["ok"] is True
    assert E.audience_translation("نص", "رسمي", False)["ok"] is False


def test_terminology_and_tone():
    assert E.terminology_consistency([{"source": "a", "target": "ب"}])["ok"] is True
    bad = E.terminology_consistency([{"source": "a", "target": "ب"}, {"source": "a", "target": "ج"}])
    assert bad["ok"] is False
    assert E.author_tone("نص")["ok"] is False
    assert E.author_tone("نص", "مؤيد")["ok"] is False
    assert E.author_tone("نص", "مؤيد", "دليل")["ok"] is True


def test_title_example_fact():
    assert E.title_fit("عنوان", "فيه عنوان")["ok"] is True
    assert E.title_fit("شيء", "فكرة")["ok"] is False
    assert E.example_function("مثال")["ok"] is False
    assert E.example_function("مثال", "توضيح")["ok"] is True
    out = E.fact_vs_prediction(["جملة", "جملة"], ["حقيقة", "توقع"])
    assert out["facts"] == 1 and out["predictions"] == 1
    assert E.fact_vs_prediction(["ج"], ["غامض"])["ok"] is False


def test_connectors_and_forms():
    assert E.connectors_choice("سبب", "because")["ok"] is True
    assert E.connectors_choice("سبب", "but")["ok"] is False
    assert E.connectors_choice("غير معروف", "and")["ok"] is False
    assert E.participle_check("running", "اسم فاعل")["ok"] is True
    assert E.participle_check("running", "شيء")["ok"] is False
    assert E.comparison_forms("fast", 1)["comparative"] == "faster"
    assert E.comparison_forms("beautiful", 3)["comparative"] == "more beautiful"


def test_place_cause():
    assert E.place_preposition("مدينة/شارع", "in")["ok"] is True
    assert E.place_preposition("سطح", "in")["ok"] is False
    assert E.place_preposition("نقطة محددة")["answer"] == "at"
    assert E.cause_effect_forms("سبب", "due to")["ok"] is True
    assert E.cause_effect_forms("نتيجة", "due to")["ok"] is False


def test_abbreviations_contractions():
    assert E.abbreviation_expand("brb")["meaning"] == "be right back"
    assert E.abbreviation_expand("zzz")["ok"] is False
    assert E.contractions("I am")["contracted"] == "I'm"
    assert E.contractions("don't")["full"] == "do not"
    assert E.contractions("xyz")["ok"] is False


def test_greetings_pretentious_chat():
    assert E.greetings_real_vs_book("how do you do", "أصدقاء")["ok"] is False
    assert E.greetings_real_vs_book("hi", "أصدقاء")["ok"] is True
    assert E.pretentious_english("I will utilize it")["ok"] is False
    assert E.pretentious_english("I will use it")["ok"] is True
    assert E.pretentious_english("furthermore", "also")["ok"] is True
    assert E.chat_style("hi", "دردشة")["ok"] is True
    assert E.chat_style(" ".join(["word"] * 40), "دردشة")["ok"] is False


def test_polite_variants_speech_dialect():
    assert E.polite_request("Give me water")["ok"] is False
    assert E.polite_request("Could you please pass water", polite=True)["ok"] is True
    assert E.us_uk_variant("colour")["other"] == "color"
    assert E.us_uk_variant("table")["other"] is None
    assert E.linking_speech(["pick", "it", "up"], True)["ok"] is True
    assert E.linking_speech(["pick"], True)["ok"] is False
    assert E.dialect_pronunciation("water", "أمريكي", "/ˈwɑːtər/")["ok"] is True
    assert E.dialect_pronunciation("water", "لهجة")["ok"] is False
    assert E.dialect_pronunciation("water", "بريطاني")["ok"] is False
