from kemet_ext import handwriting_forms as H


def test_letter_size_and_baseline():
    assert H.letter_size([10, 10.5, 10.2])["ok"] is True
    assert H.letter_size([5, 15])["ok"] is False
    assert H.letter_size([10])["ok"] is False
    assert H.baseline_stability([0.5, 1.0])["ok"] is True
    assert H.baseline_stability([3.0])["ok"] is False
    assert H.baseline_stability([])["ok"] is False


def test_connection_and_extensions():
    assert H.letter_connection(18, 20)["ok"] is True
    assert H.letter_connection(10, 20)["ok"] is False
    assert H.letter_connection(5, 3)["ok"] is False
    assert H.extension_balance([10, 11])["ok"] is True
    assert H.extension_balance([10, 25])["ok"] is False


def test_overlap_heights_spacing():
    assert H.word_overlap([3, 4])["ok"] is True
    assert H.word_overlap([1, 4])["ok"] is False
    assert H.height_consistency([10, 11, 10.5])["ok"] is True
    assert H.height_consistency([5, 15])["ok"] is False
    assert H.line_spacing([6, 6.5])["ok"] is True
    assert H.line_spacing([2, 9])["ok"] is False


def test_diacritics_and_letters():
    assert H.diacritics_clarity(1, 20)["ok"] is True
    assert H.diacritics_clarity(8, 20)["ok"] is False
    assert H.word_end_letters(9, 10)["ok"] is True
    assert H.word_end_letters(5, 10)["ok"] is False
    assert H.word_middle_letters(9, 10)["ok"] is True
    assert H.word_middle_letters(5, 10)["ok"] is False


def test_word_shape_and_starts():
    assert H.word_shape_consistency(["شكل"])["ok"] is True
    assert H.word_shape_consistency(["شكل", "شكل تاني"])["ok"] is False
    assert H.word_shape_consistency([])["ok"] is False
    assert H.word_starts(9, 10)["ok"] is True
    assert H.word_starts(4, 10)["ok"] is False


def test_alignment_and_corrections():
    assert H.paragraph_alignment([10, 11])["ok"] is True
    assert H.paragraph_alignment([10, 20])["ok"] is False
    assert H.corrected_word("صح", False)["ok"] is True
    assert H.corrected_word("صح", True)["ok"] is False
    assert H.corrected_word("", False)["ok"] is False


def test_page_and_limited_space():
    assert H.page_distribution(3, 0.7)["ok"] is True
    assert H.page_distribution(3, 0.2)["ok"] is False
    assert H.page_distribution(3, 0.99)["ok"] is False
    assert H.limited_space_handwriting(0.9, 0.85)["ok"] is True
    assert H.limited_space_handwriting(0.9, 0.4)["ok"] is False
    assert H.limited_space_handwriting(1.5, 0.4)["ok"] is False


def test_readability_progress():
    out = H.readability_progress([{"score": 5}, {"score": 8}])
    assert out["trend"] == "تحسن"
    assert H.readability_progress([{"score": 8}, {"score": 5}])["trend"] == "تراجع"
    assert H.readability_progress([{"score": 5}])["ok"] is False
