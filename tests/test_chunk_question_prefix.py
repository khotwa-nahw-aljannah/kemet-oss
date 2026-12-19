"""سؤال المقطع يتقرا من البنك بالشكلين: «سؤال:» و«السؤال:».

١٧ ديسمبر ٢٠٢٦: البنك المُخرَّج في `data/sharia-bank-chunks.json` كله (١٣٩١
مقطع) بيكتب «سؤال:» من غير «ال»، والنمط كان بيدوّر على «السؤال:» بس — فكل
مقاطع البنك كانت بترجع سؤال فاضي، و`same_question` مااشتغلتش ولا مرة، ومسار
«الرد الجاهز على سؤال موجود حرفيًا» كان ميت من غير ما حد ياخد باله.
"""

import json
import pathlib

from app.brain import rag_chat


def test_a_bank_chunk_that_says_soaal_is_read():
    hit = {"body": "سؤال: مين فاز بكأس العالم ٢٠٢٢؟\nالإجابة: الأرجنتين."}
    assert rag_chat.chunk_question(hit) == "مين فاز بكأس العالم ٢٠٢٢؟"


def test_a_chunk_that_says_al_soaal_is_still_read():
    hit = {"body": "السؤال: كم عدد أركان الإسلام؟\nالإجابة: خمسة."}
    assert rag_chat.chunk_question(hit) == "كم عدد أركان الإسلام؟"


def test_a_chunk_without_a_question_returns_nothing():
    assert rag_chat.chunk_question({"body": "نص درس عادي بدون سؤال."}) == ""


def test_every_chunk_in_the_shipped_bank_yields_its_question():
    path = pathlib.Path("data/sharia-bank-chunks.json")
    if not path.exists():  # pragma: no cover — الداتا مش في الشجرة
        return
    rows = json.loads(path.read_text())
    missing = [row["doc_id"] for row in rows
               if not rag_chat.chunk_question({"body": row.get("body") or ""})]
    assert not missing, f"{len(missing)} مقطع في البنك من غير سؤال: {missing[:5]}"
