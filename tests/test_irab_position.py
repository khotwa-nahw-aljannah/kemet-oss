"""محقق المحل الإعرابي: أدوار حقيقية وعلامات حقيقية، والحكم من الجدول."""
import pytest

from app.brain import irab_position as irab


def test_the_expected_case_of_the_common_roles_is_right():
    assert irab.expected_case("مبتدأ") == "رفع"
    assert irab.expected_case("مفعول به") == "نصب"
    assert irab.expected_case("اسم مجرور") == "جر"
    assert irab.expected_case("اسم إن") == "نصب"
    assert irab.expected_case("نعت") is None


def test_a_role_with_the_right_marker_passes():
    out = irab.check("مبتدأ", "رفع", "الضمة", word="الطالبُ")

    assert out["ok"] is True and out["expected"] == "رفع"
    assert "صح" in out["text"]


def test_a_role_with_the_wrong_case_is_refused_and_named():
    out = irab.check("مبتدأ", "نصب", "الفتحة", word="الطالبَ")

    assert out["ok"] is False
    assert out["expected"] == "رفع" and out["given"] == "نصب"
    assert "لازم رفع" in out["text"]


def test_the_right_case_with_the_wrong_marker_is_caught():
    out = irab.check("فاعل", "رفع", "الفتحة", word="الطالبَ")

    assert out["ok"] is False
    assert "مش من علامات" in out["text"]


def test_a_built_word_gets_a_position_not_a_marker():
    out = irab.check("مبتدأ", "رفع", "الضمة", word="هو")

    assert out["ok"] is False and out["built"] is True
    assert "مبني في محل رفع" in out["text"]


def test_a_follower_role_takes_the_case_of_what_precedes_it():
    out = irab.check("نعت", "جر", "", word="المجتهدِ")

    assert out["ok"] is True and out["expected"] is None
    assert "بياخد حكم ما قبله" in out["text"]


def test_an_unknown_role_is_refused_instead_of_guessed():
    with pytest.raises(irab.IrabError):
        irab.check("حاجة غريبة", "رفع")


def test_the_checker_is_reachable_as_a_tool():
    import asyncio

    from app import tool_executor

    good = asyncio.run(tool_executor.execute(
        "arabic.check_irab", {"role": "اسم إن", "case": "نصب", "marker": "الفتحة"}))
    bad = asyncio.run(tool_executor.execute(
        "arabic.check_irab", {"role": "اسم إن", "case": "رفع"}))

    assert good["ok"] is True
    assert bad["ok"] is False and "نصب" in bad["text"]
