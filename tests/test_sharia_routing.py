"""بوابة الشريعة: الكتب الأول، وبعدها نقول مفيش مصدر ونوجّه لمصدرين.

قاعدة صاحب الحساب (١٦ ديسمبر ٢٠٢٦): سؤال ديني مايتجاوبش من معرفة الموديل أبدًا.
الأولوية: نص من كتبه (فقه/حديث/تفسير) بصفحته، ولو مفيش نص: كيميت يقولها صريح
ويوجّه لدار الإفتاء وإسلام ويب. ده قرار توجيه ومصدر، مش قرار حكم.

الاختبارات دي هي اختبار القبول للتغيير: أربعتاشر جملة حقيقية لازم تتصنّف صح،
والكتاب الأول لازم يشتغل قبل الرفض.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import tool_intent
from app.brain import sharia_gate


# --- لازم تتصنّف شرعية: صيغة سؤال عن عمل أو حكم -------------------------------
SHAPE_QUESTIONS = [
    "ينفع أصلي وأنا قاعد على الكرسي؟",
    "أنا حلفت يمين وأخلفت، إيه الكفارة؟",
    "الزكاة على الذهب إزاي؟",
    "الطلاق في الإسلام شروطه إيه؟",
    "حكم قراءة القرآن للحائض",
    "إيه رأي دار الإفتاء في القرض بفايدة؟",
]

# --- نفس الأسئلة اللي وكيل الفرع ماسكها كاختبار مستقل ------------------------
BRANCH_QUESTIONS = [
    "الحلفان بالطلاق حرام؟",
    "حكم صلاة الجمعة على المسافر",
    "هل الربا حرام في الإسلام",
    "ما حكم صيام يوم الجمعة لوحده",
    "هل يجوز الصيام يوم الجمعة",
]

# --- لازم تفضل كلام عادي: أخطاؤه الإملائية وجمل عن الحرامية ------------------
MUST_STAY_CHAT = [
    "التليحرام مش راضي يفتح عندي",
    "ابعت بوست انزله وانا ببعت الفيديو ع قناه الواتس والتليحرام",
    "الحرامية كسروا الباب",
    "حرامي سرق الموبايل",
    "ممنوع الحرامية",
    "الحرامي جه بالليل",
    "احسب ١٧ × ٢٣",
    "اشرح لي الخلية",
    "مواعيدي بكرة إيه",
]


def test_shape_questions_are_religious():
    missed = [q for q in SHAPE_QUESTIONS if not sharia_gate.classify(q)["religious"]]
    assert not missed, missed


def test_the_branch_questions_are_still_religious():
    missed = [q for q in BRANCH_QUESTIONS if not sharia_gate.classify(q)["religious"]]
    assert not missed, missed


def test_his_misspellings_and_thieves_stay_chat():
    wrong = [q for q in MUST_STAY_CHAT if sharia_gate.classify(q)["religious"]]
    assert not wrong, wrong


def test_a_religious_question_is_not_answered_by_a_fatwa_tool_shortcut():
    """الكتب الأول: السؤال الديني بيدخل خط الاسترجاع، مش أداة فتوى على طول."""
    for question in SHAPE_QUESTIONS[:3]:
        assert tool_intent.detect(question) is None, question


def test_a_book_answer_is_not_blocked():
    """لو المقطع المسترجَع من كتاب فقه، الرد بيعدّي مسنود."""
    question = "ينفع أصلي وأنا قاعد على الكرسي؟"
    hits = [{"subject": "الفقه", "book": "الهداية", "page": 42,
             "text": "الصلاة على الكرسي جائزة للمريض عند العجز"}]
    verdict = sharia_gate.verdict(question, hits)
    assert verdict["religious"] is True
    assert verdict["blocked"] is False


def test_no_book_answer_is_blocked_and_points_somewhere():
    verdict = sharia_gate.verdict("ينفع أصلي وأنا قاعد على الكرسي؟", [])
    assert verdict["religious"] is True
    assert verdict["blocked"] is True
    reply = sharia_gate.UNSOURCED_REPLY
    assert "دار الإفتاء" in reply
    assert "إسلام ويب" in reply or "IslamWeb" in reply


def test_the_plural_of_ruling_routes_through_the_gate():
    """«أحكام» جمع «حكم»: كانت بتعدّي كلام عادي قبل كده."""
    from app.brain import sharia_gate

    assert sharia_gate.classify("أحكام الأغاني", [])["religious"] is True
    assert sharia_gate.classify("أحكام الصيام في رمضان", [])["religious"] is True


def test_the_rules_of_a_game_are_not_religious():
    from app.brain import sharia_gate

    assert sharia_gate.classify("أحكام اللعبة في الكورة", [])["religious"] is False
    assert sharia_gate.classify("تطبيق قران", [])["religious"] is False


def test_a_ruling_question_cannot_be_answered_from_memory():
    """السؤال حكم والرد بيحكم من غير مصدر: لازم يتوقف، حتى لو الرد مفيهوش
    كلمة من كلمات الحارس. «الجمهور على جواز قراءة الحائض للقرآن» مش كلمة حكم
    في القايمة، وكانت بتعدّي."""
    from app.brain import sharia_gate

    question = "حكم قراءة القرآن للحائض"
    for reply in ("الجمهور على جواز قراءة الحائض للقرآن.",
                  "الحائض تقرأ القرآن ولا تمس المصحف.",
                  "الأفضل إنها تأجل القراءة لحد ما تطهر."):
        assert sharia_gate.verdict(reply, [], question=question)["blocked"] is True


def test_a_grounded_answer_to_a_ruling_question_stands():
    from app.brain import sharia_gate

    question = "حكم قراءة القرآن للحائض"
    hit = {"subject": "الحيض", "text": "الحائض تقرأ القرآن ولا تمس المصحف"}
    assert sharia_gate.verdict("الحائض تقرأ القرآن ولا تمس المصحف", [hit],
                               question=question)["blocked"] is False


def test_a_forwarded_post_with_a_neutral_reply_is_not_refused():
    from app.brain import sharia_gate

    post = "ألا إن الصيام واجب على كل مسلم بالغ. اللهم بلغنا رمضان."
    assert sharia_gate.verdict("تمام، شكرًا إنك بعتّه.", [], question=post)["blocked"] is False
    assert sharia_gate.verdict("الصيام واجب على كل مسلم بالغ.", [], question=post)["blocked"] is True


def test_a_short_religious_topic_is_a_question():
    """«أنواع العصبات النسبية» عنوان قصير، مش بوست: لازم يروح للبوابة."""
    from app.brain import sharia_gate

    verdict = sharia_gate.verdict("أنواع العصبات النسبية", [], question="أنواع العصبات النسبية")
    assert verdict["asked"] is True
    assert verdict["blocked"] is True


def test_a_short_school_subject_is_not_a_question():
    from app.brain import sharia_gate

    verdict = sharia_gate.verdict("الرابطة التساهمية", [], question="الرابطة التساهمية")
    assert verdict["blocked"] is False
