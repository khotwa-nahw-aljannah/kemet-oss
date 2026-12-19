"""اختبار حفظ الذرات: معادلات حقيقية، والحكم من عدّ الذرات."""
import pytest

from app.brain import chem_balance as chem


def test_a_correctly_balanced_equation_passes():
    out = chem.check("2H2 + O2 -> 2H2O")

    assert out["balanced"] is True
    assert out["left"] == {"H": 4, "O": 2} and out["right"] == {"H": 4, "O": 2}
    assert "متوازنة" in out["text"]


def test_a_missing_coefficient_is_caught_with_the_element_named():
    out = chem.check("H2 + O2 -> H2O")

    assert out["balanced"] is False
    assert out["unbalanced"] == {"O": 1}
    assert "O" in out["text"] and "المتفاعلات" in out["text"]


def test_parentheses_and_a_combustion_equation_are_counted_right():
    out = chem.check("CH4 + 2O2 -> CO2 + 2H2O")

    assert out["balanced"] is True
    assert chem.check("Ca(OH)2 + 2HCl -> CaCl2 + 2H2O")["balanced"] is True


def test_an_extra_atom_on_the_right_is_reported_as_an_excess():
    out = chem.check("Fe + O2 -> Fe2O3")

    assert out["balanced"] is False
    assert out["unbalanced"] == {"Fe": -1, "O": -1}
    assert "النواتج" in out["text"]


def test_arabic_indic_digits_and_the_arabic_arrow_work():
    out = chem.check("٢H2 + O2 → ٢H2O")

    assert out["balanced"] is True


def test_a_formula_that_cannot_be_read_says_so_instead_of_guessing():
    with pytest.raises(chem.ChemError):
        chem.check("H2O")
    with pytest.raises(chem.ChemError):
        chem.check("Ca(OH2 -> CaO")


def test_the_checker_is_reachable_as_a_tool_and_returns_a_verdict():
    import asyncio

    from app import tool_executor

    good = asyncio.run(tool_executor.execute(
        "chem.check_balance", {"equation": "N2 + 3H2 -> 2NH3"}))
    bad = asyncio.run(tool_executor.execute(
        "chem.check_balance", {"equation": "N2 + H2 -> NH3"}))

    assert good["balanced"] is True
    assert bad["balanced"] is False and "H" in bad["text"]


def test_equations_inside_a_reply_are_found_and_unbalanced_ones_are_flagged():
    reply = ("المعادلة المطلوبة: H2 + O2 -> H2O. وللاحتراق: "
             "CH4 + 2O2 -> CO2 + 2H2O.")

    notes = chem.notes_for(reply)

    assert len(notes) == 1
    assert notes[0]["equation"].startswith("H2 + O2")
    assert notes[0]["unbalanced"] == {"O": 1}


def test_a_correctly_balanced_reply_gets_no_note_at_all():
    reply = "احتراق الميثان: CH4 + 2O2 -> CO2 + 2H2O"

    assert chem.notes_for(reply) == []


def test_prose_without_an_equation_gets_no_note():
    assert chem.notes_for("المعادلة لازم تكون متوازنة عشان الذرات تتحفظ.") == []
