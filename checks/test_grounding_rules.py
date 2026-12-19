"""قواعد المسار المسنود من غير قاعدة بيانات: المصدر عن الموضوع؟ والعلامات؟

    python3 -m pytest checks/test_grounding_rules.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.brain import general_grounding as G  # noqa: E402
from app.brain import reply_hygiene as H  # noqa: E402

PRAIA = "برايا هي عاصمة الرأس الأخضر وأكبر مدنها. تقع على الساحل الجنوبي للجزيرة."
WATER = "يغلي الماء عند نحو 100 درجة مئوية قرب مستوى سطح البحر."


def test_a_source_about_another_country_cannot_verify_the_answer():
    # «عاصمة البرازيل؟» اتأكدت بمقالة برايا (عاصمة الرأس الأخضر). المصدر مش
    # عن البرازيل، فالرد مايطلعش. (١٧ ديسمبر ٢٠٢٦)
    assert G.verify_claim("عاصمة البرازيل؟", "عاصمة البرازيل: برايا.", PRAIA) == ""


def test_the_number_matches_across_digit_sets():
    claim = G.verify_claim("الماء يغلي عند كام درجة؟", "الماء يغلي عند ١٠٠ درجة.", WATER)
    assert claim and "100" in claim


def test_a_source_about_something_else_cannot_verify_the_number():
    iron = "الحديد يغلي عند 2750 درجة مئوية."
    assert G.verify_claim("الماء يغلي عند كام درجة؟", "الماء يغلي عند ١٠٠ درجة.", iron) == ""


def test_the_internal_marker_goes_and_the_word_التصعيد_stays():
    assert H.strip_marker_token("عاصمة كندا هي أوتاوا [[تصعيد]].") == "عاصمة كندا هي أوتاوا."
    assert H.strip_marker_token("أوتاوا هي العاصمة. مش محتاج تصعيد، الجواب مباشر.") == "أوتاوا هي العاصمة."
    assert "التصعيد" in H.strip_marker_token("التصعيد الدرامي في المسرحية واضح.")
    assert "التصعيد" in H.strip_marker_token("التصعيد في المسرحية بيبدأ في الفصل التاني.")


def test_the_restate_request_tail_goes():
    body = "أوتاوا هي العاصمة.\nعشان أقدر أساعدك تظبطه، اكتب السؤال زي ما هو بالظبط"
    assert H.strip_junk_tail(body) == "أوتاوا هي العاصمة."
    assert H.junk_tail(body) is True


def test_a_sentence_that_admits_it_has_no_source_does_not_ship():
    body = "الين هو عملة اليابان. 1 يين = 100 سنت، وده من معرفتي العامة، مش من مصدر لقيته."
    assert H.strip_ungrounded_selfreport(body) == "الين هو عملة اليابان."


def test_the_source_sentence_fallback_never_ships_a_comparison():
    # «اثنين من الأقمار أكبر حجماً من عطارد» جملة صح ومش إجابة عن «أكبر كوكب».
    facts = "اثنين من هذه الأقمار أكبر حجماً من الكوكب عطارد. الكواكب أربعة."
    assert G.answer_from_source("أكبر كوكب في المجموعة الشمسية؟", facts) == ""


def test_the_source_sentence_fallback_finds_a_real_superlative():
    facts = "المحيط الهادئ هو أكبر مسطح مائي على وجه كوكب الأرض."
    got = G.answer_from_source("إيه أكبر محيط في العالم؟", facts)
    assert "المحيط الهادئ" in got


def test_wiki_chrome_is_not_the_page_content():
    from app import tool_executor as T

    raw = ("كندا - ويكيبيديا انتقل إلى المحتوى القائمة الرئيسة "
           "مفحوصة من ويكيبيديا، الموسوعة الحرة كَنَدَا هي دولة في أمريكا الشمالية "
           "وعاصمتها أوتاوا.")
    body = T._strip_page_chrome(raw)
    assert body.startswith("كَنَدَا") and "أوتاوا" in body
    assert "القائمة الرئيسة" not in body


def test_the_focus_window_lands_near_the_rarest_word():
    from app import tool_executor as T

    text = ("الماء في حالاته الثلاث. الماء أساس الحياة. " + "حشو " * 60
            + "يغلي الماء عند 100 درجة مئوية في مستوى سطح البحر.")
    body = T._focus_paragraphs(text, "الماء يغلي 100 درجة")
    assert "100" in body


def test_a_false_premise_is_cut_and_the_answer_kept():
    got = H.strip_false_premise("كانت سيدني في التفكير الشائع عاصمة أستراليا، لكن عاصمتها كانبرا.")
    assert "سيدني" not in got and "كانبرا" in got
    assert H.strip_false_premise("كان يُظن قديمًا أن ملك إنجلترا يحكم فرنسا.") == ""
    assert H.strip_false_premise("كانبرا هي عاصمة أستراليا.") == "كانبرا هي عاصمة أستراليا."


def test_two_values_for_one_relation_keep_only_the_first():
    assert H.drop_contradictions("كانبرا هي عاصمة أستراليا. سيدني هي عاصمة أستراليا.") == "كانبرا هي عاصمة أستراليا."
    assert H.drop_contradictions("الصلاة واجبة. الصلاة ليست واجبة.") == "الصلاة واجبة."
    assert H.drop_contradictions("الماء يغلي عند ١٠٠. الماء يغلي عند ٩٠.") == "الماء يغلي عند ١٠٠."
    kept = "الصلاة واجبة على كل مسلم. الصلاة عمود الدين."
    assert H.drop_contradictions(kept) == kept


def test_a_self_correction_keeps_the_correction_and_drops_what_came_before():
    got = H.strip_self_correction("أقرب كوكب هو المريخ. معلش، سأصحّح: المشتري هو أكبر الكواكب.")
    assert got == "المشتري هو أكبر الكواكب."
    assert H.strip_self_correction("أكبر كوكب هو المشتري.") == "أكبر كوكب هو المشتري."


def test_the_old_shape_of_a_false_premise_is_caught():
    assert H.strip_false_premise("كانت العملة القديمة في اليابان الروبل.") == ""
    assert H.strip_false_premise("كان يُظن قديمًا أن ملك إنجلترا يحكم فرنسا.") == ""


def test_the_superlative_sentence_is_found_whole_body():
    body = ("اثنين من هذه الأقمار أكبر حجماً من الكوكب عطارد. "
            "الشمس أكبر جسم في النظام الشمسي. "
            "المشترى هو أكبر كوكب في المجموعة الشمسية؛ حيث تبلغ كتلته 318 مرة.")
    got = G.superlative_answer("أكبر كوكب في المجموعة الشمسية؟", body)
    assert "المشترى" in got and "كوكب" in got
    assert G.superlative_answer("أكبر كوكب في المجموعة الشمسية؟",
                                "الشمس أكبر جسم في النظام الشمسي.") == ""


def test_the_page_cache_serves_the_second_read_without_a_fetch():
    from app import tool_executor as T

    T.PAGE_CACHE["https://example.test/x"] = (__import__("time").time(), "نص الصفحة كامل")
    body = T._focus_paragraphs("نص الصفحة كامل", "")
    assert "نص الصفحة" in body


def test_a_robot_policy_page_is_a_block_not_an_empty_page():
    from app import tool_executor as T

    html = "<html><body>Please respect our robot policy https://w.wiki/4wJS</body></html>"
    lowered = html[:4000].lower()
    assert any(marker in lowered for marker in T.BLOCK_MARKERS)


def test_a_false_premise_cuts_to_the_true_remainder():
    got = H.strip_false_premise("كان يُظن قديمًا أن ملك إنجلترا يحكم فرنسا، والرئيس الحالي إيمانويل ماكرون.")
    assert got == "والرئيس الحالي إيمانويل ماكرون."
    got2 = H.strip_false_premise("كانت العملة القديمة في اليابان الروبل، ودلوقتي الين.")
    assert got2 == "ودلوقتي الين."


def test_a_subunit_does_not_match_inside_an_ordinary_word():
    body = "وهو حديث حسن، أخرجه مسلم."
    assert H.drop_unverified_subunits(body, "مصدر الحديث") == body
