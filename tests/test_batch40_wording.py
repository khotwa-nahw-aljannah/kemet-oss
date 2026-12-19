"""Batch 40: the approved wording table. Each fixed line says what happened and
what he can do next, with no line that justifies itself.

These pin the shipped text. They fail on the build before this batch.
"""
from app import image_gen, web_search
from app.brain import drafting, followup, grounding, provenance

SELF_JUSTIFYING = ("من دماغي", "بالتخمين", "مش هأركن", "أقدر أركن")


def test_the_greetings_and_the_not_understood_line_are_the_approved_text():
    assert drafting.RATE_LIMIT_NOTICE == (
        "رسايلك وصلت كتير في وقت قصير. استنى دقيقة وابعتلي تاني."
    )
    src = open(drafting.__file__, encoding="utf-8").read()
    for line in (
        "وعليكم السلام ورحمة الله. اتفضل، محتاج إيه؟",
        "أهلاً بيك. اتفضل، محتاج إيه؟",
        "مفهمتش قصدك. اكتبهولي بشكل تاني؟",
    ):
        assert line in src
    for old in ("أخبارك إيه", "عامل إيه", "وضّحلي أكتر"):
        assert old not in src


def test_the_stall_and_tax_lines_are_the_approved_text():
    assert grounding.HONEST_UNCERTAIN == (
        "دورت وملقيتش مصدر واضح للسؤال ده. جرّب تسأل بشكل تاني أو تحدد أكتر."
    )
    assert grounding.TAX_SILENT == (
        "لقيت السعر بس المصدر مش بيقول لو فيه ضريبة. مش هقدر أأكد الرقم النهائي."
    )
    assert grounding.missing_side("نتفليكس") == "ملقيتش سعر نتفليكس في مصدر واضح."
    assert grounding.found_without_figure() == (
        "لقيت صفحات فيها أرقام، بس مفيهاش رقم يجاوب سؤالك بالظبط."
    )
    assert grounding.found_without_figure("شاهد") == (
        "لقيت صفحات عن شاهد، بس مفيهاش رقم يجاوب سؤالك بالظبط."
    )
    assert grounding.periods_disagree() == (
        "الرقمين مش على نفس المدة، فمقارنتهم مش هتطلع صح. قولي المدة اللي تقصدها."
    )


def test_the_source_lines_are_the_approved_text():
    assert provenance.NO_SAVED_SOURCE == (
        "مفيش مصدر محفوظ للرد ده. اسألني تاني عن المعلومة وأنا أدور عليها."
    )
    assert provenance.no_such_figure(["49.99"]) == "مفيش رد قريب فيه 49.99. تقصد رد تاني؟"
    assert provenance.no_source_for_figure(["49.99"]) == (
        "مفيش مصدر محفوظ لـ 49.99. اسألني عنه تاني وأنا أدور."
    )


def test_the_follow_up_search_and_image_lines_are_the_approved_text():
    assert followup.ASK_WHICH_SERVICE == "تقصد أنهي خدمة؟ اكتب اسمها وأجيبلك السعر."
    assert followup.ASK_WHICH_PERIOD == "تقصد السعر الشهري ولا السنوي؟"
    assert web_search.STILL_SEARCHING == "لسه بدور على الإجابة. هبعتهالك أول ما ألاقيها."
    assert image_gen.HONEST_LIMITS_AR == (
        "الصورة مجانية. مش بقدر أكتب عربي جوه الصورة، "
        "ولا أعمل نفس الوش في أكتر من صورة."
    )


def test_no_reply_facing_line_justifies_itself():
    for line in (
        grounding.HONEST_UNCERTAIN,
        grounding.TAX_SILENT,
        grounding.periods_disagree(),
        grounding.found_without_figure(),
        provenance.NO_SAVED_SOURCE,
        provenance.no_source_for_figure(["1"]),
    ):
        for phrase in SELF_JUSTIFYING:
            assert phrase not in line
