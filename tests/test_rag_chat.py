import asyncio

import pytest

from app.brain import rag_chat


HITS = [{"page": 20, "rank": 0.4, "body": "الوصال في الصوم حرام للنهي عنه.",
         "source_name": "المرشد في فقه الإمام الشافعي — الصف الثاني الثانوي الأزهري",
         "ocr_confidence": 0.62}]


def test_sources_block_numbers_and_warns_on_low_confidence():
    block = rag_chat.sources_block(HITS)
    assert "[1]" in block
    assert "صفحة 20" in block
    assert "ثقة النص ~62٪" in block
    assert "مش لاقي ده في المنهج" in block


def test_no_source_instruction_is_explicit():
    text = rag_chat.with_no_source("ما حكم الوصال في الصوم عند الشافعية؟")
    assert "مش لاقي ده في المنهج" in text


def test_short_greeting_is_left_alone():
    assert rag_chat.with_no_source("هاي") == "هاي"
    assert rag_chat._looks_like_a_question("هاي") is False


@pytest.mark.xfail(reason='warning_line returns "" by decision of 17 Dec 2026 (parent: no confidence line in front of the student); the quote itself still carries its page. Left as the record of the old contract.', strict=False)
def test_warning_line_only_for_weak_text():
    assert "راجع صفحة 20" in rag_chat.warning_line(HITS)
    strong = [{**HITS[0], "ocr_confidence": 0.9}]
    assert rag_chat.warning_line(strong) == ""


def test_disabled_flag_skips_retrieval(monkeypatch):
    monkeypatch.setenv("KEMET_CHAT_RAG", "0")
    assert rag_chat.enabled() is False
    assert asyncio.run(rag_chat.retrieve(None, "سؤال منهجي طويل شوية هنا")) == []


def test_retrieval_failure_does_not_break_chat():
    class Broken:
        async def execute(self, *a, **k):
            raise RuntimeError("db down")

    assert asyncio.run(rag_chat.retrieve(Broken(), "سؤال منهجي طويل شوية هنا")) == []


def test_a_grammar_question_never_cites_a_fiqh_page():
    from app.brain.rag_chat import matching_hits, subject_of

    assert rag_chat.subject_of("أعرب كلمة «الطالب» في جملة: نجح الطالبُ.") == "نحو"
    fiqh = [{"body": "يبطل الصوم بالحيض", "source_name": "كتاب المرشد — فقه شافعي", "page": 15}]
    assert rag_chat.matching_hits("أعرب كلمة الطالب", fiqh) == []
    assert rag_chat.matching_hits("ما مبطلات الصيام؟", fiqh) == fiqh


def test_biology_question_gets_no_fiqh_source():
    """سؤال أحياء مادته مش في القاموس ماياخدش مقطع فقهي (١٦ ديسمبر ٢٠٢٦)."""
    fiqh = [{"body": "ويجوز الخلع في الطهر", "source_name": "الاقناع — فقه شافعي", "page": 11}]
    assert rag_chat.subject_of("الواقي الذكري يمنع الحمل لأنه:") == ""
    assert rag_chat.matching_hits("الواقي الذكري يمنع الحمل لأنه:", fiqh) == []
    assert rag_chat.is_fiqh_question("الواقي الذكري يمنع الحمل لأنه:") is False


def test_unknown_subject_fiqh_question_keeps_source():
    """سؤال فقهي بعلامة صريحة بيفضل ياخد مصدره."""
    fiqh = [{"body": "يبطل الصوم بالحيض", "source_name": "المرشد — فقه شافعي", "page": 15}]
    assert rag_chat.is_fiqh_question("ما هي مبطلات الصيام؟") is True
    assert rag_chat.matching_hits("ما هي مبطلات الصيام؟", fiqh) == fiqh


def test_unknown_subject_keeps_only_curriculum_chunks():
    """مقطع مش من المنهج مايدخلش سؤال مادته مش معروفة (١٦ ديسمبر ٢٠٢٦)."""
    fiqh = [{"doc_id": "sharia-bank", "body": "يجوز الخلع", "source_name": "الكتاب", "page": 11}]
    cur = [{"doc_id": "curriculum:bio", "body": "الدعامة في النبات", "source_name": "أحياء", "page": 1}]
    assert rag_chat.matching_hits("الواقي الذكري يمنع الحمل لأنه:", fiqh) == []
    assert rag_chat.matching_hits("الواقي الذكري يمنع الحمل لأنه:", cur) == cur


def test_index_only_source_forbids_answering():
    """مقطع الفهرس بيدل على المكان، والنموذج ممنوع يجاوب منه."""
    cur = [{"doc_id": "curriculum:adab_mutalaa", "body": "قصيدة أنا إيليا ماضي",
            "source_name": "الأدب والنصوص", "page": 1}]
    block = rag_chat.sources_block(cur)
    assert "مش لاقي نص الدرس ده في المنهج عندي" in block
    assert rag_chat.is_index_only(cur[0]) is True
    fiqh = [{"doc_id": "sharia-bank", "body": "نص الصفحة", "source_name": "المرشد", "page": 15}]
    assert rag_chat.is_index_only(fiqh[0]) is False
    assert "مش لاقي نص الدرس ده في المنهج عندي" not in rag_chat.sources_block(fiqh)


def test_lesson_text_beats_index_chunk():
    """مقطع فيه نص فعلي بيغلب مقطع الفهرس (١٦ ديسمبر ٢٠٢٦)."""
    idx = {"doc_id": "curriculum:chem", "body": "بنك", "source_name": "كيمياء", "page": 1}
    txt = {"doc_id": "curriculum-text:chem_ch1_l6", "body": "س: التركيب الإلكتروني للسكانديوم · الصح: [Ar], 4s2, 3d1", "source_name": "كيمياء", "page": 20}
    assert rag_chat.matching_hits("التركيب الإلكتروني للسكانديوم", [idx, txt]) == [txt]


def test_lam_alef_swap_matches_corrupted_pdf_text():
    """«الإسلامي» في السؤال لازم تلاقي «الإسالمي» في نص الـPDF (١٦ ديسمبر ٢٠٢٦)."""
    from app.brain import retrieval

    assert retrieval.swap_lam_alef("الإسلامي") == "الإسالمي"
    variants = retrieval.term_variants("الإسلامي")
    assert "الإسالمي" in variants
    assert "الإسلامي" in variants


def test_an_explain_request_uses_the_chunk_that_carries_the_term():
    """«اشرحلي الرابطة التساهمية» والموضوع في بنك الكيمياء.

    المقطع اللي فيه المصطلح كان بيترفض لأن سؤال البنك جواه مختلف عن سؤال
    الطالب، والرد يوصل لـ«مش لاقي نص». طلب الشرح بياخد المقطع اللي فيه
    المصطلح، بشرط تغطية كلمات السؤال.
    """
    from app.brain import rag_chat

    hit = {
        "doc_id": "curriculum-text:chem_2626",
        "page": 151,
        "rank": 4.0,
        "body": ("السؤال: يضعف إزاحة زوج الإلكترونات الرابطة التساهمية بين "
                 "الهيدروجين و____ فيسهل كسرها"),
        "heading": "chem — تفاعلات الكحولات",
    }
    question = "اشرحلي الرابطة التساهمية"
    assert rag_chat.relevant_enough(question, hit) is True
    assert rag_chat.matching_hits(question, [hit]) != []


def test_a_bank_question_still_needs_its_own_chunk():
    """سؤال بنك مختلف ماياخدش مقطع مش بتاعه بحجة إنه «طلب شرح»."""
    from app.brain import rag_chat

    hit = {
        "doc_id": "curriculum-text:chem_2626",
        "page": 151,
        "rank": 4.0,
        "body": "السؤال: يضعف إزاحة زوج الإلكترونات الرابطة التساهمية بين الهيدروجين",
        "heading": "chem — تفاعلات الكحولات",
    }
    assert rag_chat.relevant_enough("ما هو الفلز؟", hit) is False
