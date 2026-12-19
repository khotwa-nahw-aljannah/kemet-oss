from kemet_ext import science_labs as L


def test_mental_math_checks_answer():
    assert L.mental_math("3+4", 7)["correct"] is True
    assert L.mental_math("3+4", 8)["correct"] is False
    assert L.mental_math("3+4", "سبعة")["ok"] is False


def test_mental_math_rejects_non_arithmetic():
    assert L.mental_math("print(1)", 1)["ok"] is False


def test_mental_algebra_solves_linear():
    out = L.mental_algebra("2x+3=7", 2)
    assert out["ok"] is True and out["solution"] == 2.0 and out["correct"] is True
    assert L.mental_algebra("2y+3=7", 2)["ok"] is False


def test_structural_geometry_needs_given_and_asked():
    assert L.structural_geometry("مثلث", {})["ok"] is False
    assert L.structural_geometry("مثلث", {"ضلع": 3})["ok"] is False
    out = L.structural_geometry("مثلث", {"ضلع": 3}, "المساحة")
    assert out["ok"] is True


def test_variable_lab_substitutes():
    out = L.variable_lab("2*x+1", "x", 3)
    assert out["result"] == 7
    assert L.variable_lab("2*x", "xy", 3)["ok"] is False


def test_function_points_and_vertex():
    out = L.function_points(1, -2, 0, xs=(-1, 0, 1))
    assert out["points"] == [(-1, 3.0), (0, 0.0), (1, -1.0)]
    assert out["vertex_x"] == 1.0


def test_chart_analysis_trend():
    out = L.chart_analysis([1, 2, 5])
    assert out["trend"] == "صاعد" and out["max"] == 5
    assert L.chart_analysis([1])["ok"] is False


def test_probability_fraction_reduced():
    out = L.probability_lab(2, 4)
    assert out["fraction"] == "1/2" and out["decimal"] == 0.5
    assert L.probability_lab(5, 4)["ok"] is False


def test_vectors_sum_and_dot():
    out = L.vectors_lab(1, 2, 3, 4)
    assert out["sum"] == (4.0, 6.0) and out["dot"] == 11.0


def test_motion_sim_equations():
    out = L.motion_sim(0, 2, 3)
    assert out["distance"] == 9.0 and out["final_velocity"] == 6.0


def test_circuit_lab_ohms_law():
    out = L.circuit_lab(10, 5)
    assert out["current"] == 2.0 and out["power"] == 20.0
    assert L.circuit_lab(10, 0)["ok"] is False


def test_lens_lab_image_distance():
    out = L.lens_lab(10, 30)
    assert out["ok"] is True and out["image_distance"] == 15.0
    assert L.lens_lab(10, 10)["image_distance"] is None


def test_reaction_balance_detects_imbalance():
    assert L.reaction_balance("H2+O2", "H2O")["balanced"] is False
    assert L.reaction_balance("H2+O2", "H2O2")["balanced"] is True


def test_periodic_lookup_known_and_unknown():
    out = L.periodic_lookup("fe")
    assert out["number"] == 26
    assert L.periodic_lookup("Xx")["known"] is False


def test_ionic_formula_balances_charges():
    out = L.ionic_formula("Ca", "Cl", 2, -1)
    assert out["formula"] == "CaCl2"
    assert L.ionic_formula("Na", "Cl", 0, -1)["ok"] is False


def test_genetics_cross_ratios():
    out = L.genetics_cross("Aa", "Aa")
    assert out["dominant"] == "3/4" and out["recessive"] == "1/4"


def test_cell_lab_known_organelle():
    assert L.cell_lab("النواة")["known"] is True
    assert L.cell_lab("عضية غريبة")["known"] is False


def test_unit_convert_uses_table_only():
    out = L.unit_convert(2, "كم", "م")
    assert out["result"] == 2000.0
    assert L.unit_convert(2, "ذراع", "م")["ok"] is False


def test_virtual_experiment_needs_variables():
    assert L.virtual_experiment("فرض", ["خطوة ١", "خطوة ٢"])["ok"] is False
    out = L.virtual_experiment("فرض", ["خطوة ١", "خطوة ٢"], {"مستقل": "الحرارة"})
    assert out["ok"] is True


def test_science_symbols_known_and_unknown():
    assert L.science_symbols("ρ")["meaning"] == "الكثافة"
    assert L.science_symbols("ζ")["known"] is False


def test_estimation_check_flags_wrong_order():
    assert L.estimation_check(1000, "م", 3)["sane"] is True
    assert L.estimation_check(1000, "م", 6)["sane"] is False
    assert L.estimation_check(-5)["ok"] is False
