"""الاقتباس لازم يكون عن السؤال نفسه (١٩ ديسمبر ٢٠٢٦)."""

from app.brain import rag_chat


def test_the_rarest_word_of_the_question_is_found():
    assert rag_chat._rare_forms("مفسدات") != ("مفسدات",)
    assert "مفطرات" in rag_chat._rare_forms("مفسدات")


def test_a_page_about_a_different_topic_is_not_quoted():
    # الصفحة دي عن حكم الميت؛ السؤال عن قراءة الفاتحة في الصلاة.
    hits = [{
        "doc_id": "book-text:mubdic_0182",
        "page": 182,
        "heading": "المبدع في شرح المقنع — صفحة 182",
        "body": ("يكون للمسلم لأن حكم الميت حكم المسلمين في غسله والصلاة عليه "
                 "وقال القاضي القياس ان يقرع بينهما " * 3),
        "rank": 1.0,
    }]
    quoted = rag_chat.nearest_quote("ما حكم قراءة الفاتحة في الصلاة؟", hits)
    assert quoted == ""
