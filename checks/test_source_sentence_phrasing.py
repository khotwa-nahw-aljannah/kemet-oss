"""جملة المصدر بتغلب صياغة موديل مكسورة.

١٧ ديسمبر ٢٠٢٦: «إيه أكبر كوكب؟» اتجاوب «أقرب كوكب لأكبر حجمًا هو المشتري».
الحقيقة صح والجملة مش جملة، والطالب بيحكم على الكلام الأول.
"""
from app.brain import general_grounding as G

PLANET_FACTS = ("المشتري هو أكبر كوكب في المجموعة الشمسية. "
                "ويبلغ قطره 142984 كيلومتر.")


def test_a_broken_model_sentence_is_replaced_by_the_source_sentence():
    broken = "أقرب كوكب لأكبر حجمًا هو المشتري"
    assert G.prefer_source_sentence("إيه أكبر كوكب؟", broken, PLANET_FACTS) == \
        "المشتري هو أكبر كوكب في المجموعة الشمسية."


def test_a_capital_answer_keeps_its_source_sentence():
    assert G.prefer_source_sentence(
        "إيه عاصمة مصر؟", "العاصمة المصرية هي القاهرة",
        "القاهرة هي عاصمة مصر. عدد سكانها ١٠٥ مليون.") == "القاهرة هي عاصمة مصر."


def test_no_source_means_no_replacement():
    assert G.prefer_source_sentence("إيه أكبر كوكب؟", "المشتري", "") == ""
