from app.brain import fact_extract


def test_extracts_likes_and_name():
    texts = [item["fact"] for item in
             fact_extract.extract("أنا بحب القهوة السادة. اسمي أحمد.")]
    assert "بيحب القهوة السادة" in texts
    assert "اسمه أحمد" in texts


def test_extracts_school_and_appointment():
    joined = " | ".join(item["fact"] for item in fact_extract.extract(
        "أنا في الصف الثالث الثانوي الأزهري. ميعادي يوم الأحد الساعة ٥."))
    assert "الصف الثالث الثانوي" in joined
    assert "ميعاده" in joined


def test_ignores_questions_and_short_text():
    assert fact_extract.extract("هل أنا بحب القهوة؟") == []
    assert fact_extract.extract("") == []


def test_keeps_the_source_message():
    facts = fact_extract.extract("أنا ساكن في دمياط")
    assert facts and facts[0]["source"] == "أنا ساكن في دمياط"


def test_no_duplicates_for_repeated_pattern():
    facts = fact_extract.extract("أنا بحب القهوة وأنا بحب القهوة")
    assert len([f for f in facts if f["fact"] == "بيحب القهوة"]) == 1
