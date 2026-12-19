

# px3-12 / px3-13 — أفعال أوسع، والادعاء مربوط بالأداة بالاسم
def test_passive_and_reported_claims_are_caught():
    from kemet_ext import honesty

    for reply in ("تم الحجز بنجاح", "اتحجزلك ميعاد بكرة", "أرسلت الرسالة",
                  "لقيت لك الكتاب", "ضيفتلك الملاحظة"):
        assert honesty.check(reply, [], has_history=False), reply


def test_ordinary_words_are_not_claims():
    from kemet_ext import honesty

    assert honesty.check("تمام، نبدأ", [], has_history=False) == []
    assert honesty.check("الجملة التانية واضحة", [], has_history=False) == []


def test_a_claim_about_a_named_failed_tool_is_a_contradiction():
    from kemet_ext import honesty

    results = [honesty.Result("search", True), honesty.Result("reminder", False)]
    broken = honesty.check("عملت لك تذكير بكرة", results, has_history=False)
    assert "claim_contradicts_failure" in broken
