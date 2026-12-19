from kemet_ext import attribution_checks as A


def test_shahid_and_mutaba():
    assert A.shahid_vs_mutaba("شاهد")["meaning"].startswith("حديث")
    assert A.shahid_vs_mutaba("متابعة")["ok"] is True
    assert A.shahid_vs_mutaba("غير كده")["ok"] is False


def test_multi_book_riwayah():
    out = A.multi_book_riwayah(["البخاري", "مسلم"])
    assert out["distinct"] == 1 and "رواية واحدة" in out["verdict"]
    assert A.multi_book_riwayah([])["ok"] is False


def test_performance_formula():
    assert A.performance_formula("رواية")["ok"] is False
    assert A.performance_formula("حدثنا فلان")["formula"] == "حدثنا"
    assert "عنعنة" in A.performance_formula("عن فلان")["meaning"]


def test_checker_and_edition_rulings():
    out = A.checker_ruling("الأرناؤوط", "حسن", "المؤلف")
    assert out["checker"] == "الأرناؤوط" and "المؤلف" in out["attribution"]
    assert A.checker_ruling("", "حسن")["ok"] is False
    same = A.edition_ruling({"١": "صحيح", "٢": "صحيح"})
    assert same["uniform"] is True
    diff = A.edition_ruling({"١": "صحيح", "٢": "ضعيف"})
    assert diff["uniform"] is False and diff["per_edition"]["٢"] == "ضعيف"


def test_sahih_li_ghairih():
    assert A.sahih_li_ghairih("صحيح لغيره", False)["ok"] is False
    assert A.sahih_li_ghairih("صحيح لغيره", True)["ok"] is True
    assert "متصل" in A.sahih_li_ghairih("صحيح لذاته", False)["reason"]
    assert A.sahih_li_ghairih("حسن", True)["ok"] is False


def test_ayah_count_and_sajdah_and_waqf():
    assert A.ayah_count_system("كوفي", 5, 5)["same"] is True
    diff = A.ayah_count_system("بصري", 5, 4)
    assert diff["same"] is False and diff["delta"] == 1
    assert A.sajdah_position("الأعراف ٢٠٦", "الأعراف ٢٠٦")["ok"] is True
    assert A.sajdah_position("الأعراف ٢٠٦", "الرعد ١٥")["ok"] is False
    assert A.waqf_type("م")["rule"] == "وقف لازم"
    assert "طريقة" in A.waqf_type("ج")["note"]
    assert A.waqf_type("؟")["ok"] is False


def test_ruling_vs_reason_and_makruh():
    out = A.ruling_vs_reason("يحرم", "")
    assert out["has_reason"] is False and "ما نخترعش" in out["verdict"]
    both = A.ruling_vs_reason("يحرم", "للنهي الصريح")
    assert both["has_reason"] is True
    assert A.makruh_usage("كراهة تحريمية")["sense"] == "تحريمي"
    assert A.makruh_usage("مكروه")["ok"] is False


def test_retraction_and_identity():
    assert A.retracted_view("قول")["retracted"] is False
    out = A.retracted_view("قول", "نص الرجوع")
    assert out["retracted"] is True and "الرجوع" in out["verdict"]
    assert A.scholar_identity("الشافعي", ["محمد بن إدريس"])["resolved"] == "محمد بن إدريس"
    assert A.scholar_identity("الشافعي", ["أ", "ب"])["ok"] is False
    assert A.scholar_identity("", ["أ"])["ok"] is False


def test_death_year_and_miracle():
    assert A.author_death_year("النووي", 676, 676)["match"] is True
    assert A.author_death_year("النووي", 631, 676)["ok"] is False
    assert A.miracle_story("")["ok"] is False
    assert A.miracle_story("كتاب", "صحيح")["ok"] is True
    assert A.miracle_story("كتاب", "ضعيف")["ok"] is False
    assert A.miracle_story("كتاب", "غير معروف")["ok"] is False


def test_sufi_and_ellipsis():
    assert A.sufi_attribution("عبارة", "مصدر أصلي")["verified"] is True
    assert A.sufi_attribution("عبارة")["verified"] is False
    assert A.ellipsis_in_quote("", False)["allowed"] is True
    assert A.ellipsis_in_quote("جزء", True)["ok"] is False
    assert A.ellipsis_in_quote("جزء", False)["ok"] is True


def test_poem_and_footnote():
    assert A.poem_attribution("حسان", True, "الديوان")["verified"] is True
    assert A.poem_attribution("حسان", False)["verified"] is False
    assert A.footnote_attribution("نص", "المؤلف")["ok"] is False
    assert A.footnote_attribution("نص", "المؤلف", "المحقق")["attributed_to"] == "المحقق"
    assert A.footnote_attribution("نص", "المؤلف", "المؤلف")["attributed_to"] == "المؤلف"


def test_double_attribution_and_title_and_witness():
    assert A.double_attribution(["أ"])["ok"] is True
    assert A.double_attribution(["أ", "ب"])["ok"] is False
    assert A.title_match("الموافقات", "الموافقات")["match"] is True
    assert A.title_match("الموافقات", "الموافقات في أصول الفقه")["match"] == "جزئي"
    assert A.title_match("الموافقات", "إحياء علوم الدين")["ok"] is False
    assert A.witness_independence([{"source": "أ"}, {"source": "ب"}])["pass"] is True
    assert A.witness_independence([{"source": "أ"}, {"source": "أ"}])["pass"] is False
    assert A.witness_independence([{"page": 1}])["ok"] is False
