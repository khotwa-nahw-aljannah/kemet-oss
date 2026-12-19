from kemet_ext import register_control as R


def test_vocalization():
    assert R.quran_hadith_vocalization("قَالَ رَسُولُ اللَّهِ")["ok"] is True
    assert R.quran_hadith_vocalization("قال رسول الله")["ok"] is False
    assert R.quran_hadith_vocalization("")["ok"] is False


def test_grammar_register():
    assert R.grammar_register("إعراب", "عامية")["ok"] is False
    assert R.grammar_register("إعراب", "فصحى")["ok"] is True
    assert R.grammar_register("فهم", "عامية")["ok"] is True


def test_detect_frustration():
    out = R.detect_frustration("خلاص مش فاهم حاجة")
    assert out["frustrated"] is True and "أبسط" in out["reply"]
    assert R.detect_frustration("تمام")["frustrated"] is False
    assert R.detect_frustration("")["ok"] is False


def test_unify_language():
    assert R.unify_session_language("فصحى")["ok"] is True
    assert R.unify_session_language("لهجة")["ok"] is False


def test_titles_formal():
    assert R.titles_formal(["أسباب التلوث"])["ok"] is True
    assert R.titles_formal(["كده خليك"])["ok"] is False
    assert R.titles_formal([])["ok"] is False


def test_conclusion_and_exam():
    assert R.formal_conclusion("شرح")["ok"] is False
    assert R.formal_conclusion("شرح", "خلاصة")["ok"] is True
    assert R.exam_mode_register("امتحان", "عامية")["ok"] is False
    assert R.exam_mode_register("امتحان", "فصحى")["ok"] is True


def test_register_shortcuts():
    assert R.quick_summary_register(True)["register"] == "عامية"
    assert R.quick_summary_register(False)["length"] == "عادي"
    assert R.exploratory_question_register()["register"] == "عامية ودودة"
    assert R.formal_subheadings(True)["headings"] == "فصحى"
    assert R.quick_review_register(True)["minutes"] == 1
    assert R.short_farewell()["open"] is True


def test_comprehension_speed():
    assert R.comprehension_speed(3, True)["speed"] == "فوري"
    assert R.comprehension_speed(30, True)["speed"] == "بطيء"
    assert R.comprehension_speed(3, False)["speed"] == "محتاج شرح"
    assert R.comprehension_speed(-1, True)["ok"] is False


def test_level_from_choice():
    assert R.level_from_choice(["ربط", "استنتاج"])["level"] == "متقدم"
    assert R.level_from_choice(["مباشر", "مباشر"])["level"] == "مبتدئ"
    assert R.level_from_choice([])["ok"] is False


def test_level_adjust():
    assert R.level_adjust_on_brevity("باختصار", True)["adjust"] is True
    assert R.level_adjust_on_brevity("باختصار", False)["adjust"] is False
    assert R.level_adjust_on_brevity("", True)["ok"] is False


def test_prose_and_history_levels():
    assert len(R.prose_levels("نص")["levels"]) == 3
    assert R.prose_levels("")["ok"] is False
    assert len(R.history_levels("معركة")["levels"]) == 3


def test_level_update_and_gap():
    assert R.level_update(3)["raise"] is True
    assert R.level_update(1)["raise"] is False
    assert R.level_update(-1)["ok"] is False
    assert R.gap_detection(1, 4)["gap"] is True
    assert R.gap_detection(3, 4)["gap"] is False
    assert R.gap_detection(0, 4)["ok"] is False


def test_match_pace():
    assert R.match_pace(50, slow_reader=True)["ok"] is True
    assert R.match_pace(200, slow_reader=True)["ok"] is False
    assert R.match_pace(200, slow_reader=False)["ok"] is True
