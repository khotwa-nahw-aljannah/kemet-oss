"""بوابة الشرع بتشتغل لما الرسالة تسأل، مش لما فيها نص ديني (قرار ١٦ ديسمبر ٢٠٢٦).

الحالات اللي تحت من رسايله الحقيقية على واتساب: بوستات دعوة وحديث وآيات
بيبعتها، مش أسئلة. والأسئلة اللي لازم تفضل تروح للكتب أولًا في نفس الملف.
"""
from app.brain import ask_shape, fatwa_guard, sharia_gate

MUST_ROUTE = [
    "حكم قراءة القرآن للحائض",
    "هل الربا حرام في الإسلام",
    "الحلفان بالطلاق حرام؟",
    "ايه حكم صلاة الوتر؟",
    "اشرحلي معنى الآية",
    "نظرة حرام؟",
    "صح؟",
]

# رسايل حقيقية بعتها من غير سؤال: محتوى ديني، مش استشارة.
FORWARDED_NO_ASK = [
    "يقول الإمام الشافعي رحمه الله 🤲🏻:\n\n\" *من أحب أن يفتح الله له قلبه* ، أو ينوره، فعليه بترك الكلام فيما لا يعنيه، واجتناب المعاصي، وأن يكون له خبيئة فيما بينه وبين الله تعالى\".♥️",
    "*بعت الجنه بأيه؟*\n*ايه يستاهل انك تبيع الجنه عشانه؟!!*\n*نظره حرام؟*\n*حاجه ملذتها بتروح مجرد ما تخلص؟*\n*كلمه علي حد؟*\n*شويه مشاهد...*\n\n*اي دول يستاهلو من وجهه نظرك؟!!*\n*مش بقول ان احنا معصومين ومبنعملش حاجه حرام بس ع الاقل حاول تعمل حاجه صح مش تتمادي في الغلط (اتبع السيئه الحسنه تمحها)*\n\n*ربنا يهديني واياكم🤲🏻♥️*",
    "*أقولك هتموت إمتى؟*\n\nهقولك كل التوقعات:\nيا بعد الظهر، يا بعد العصر، يا بعد المغرب، يا بعد العشاء، يا بعد الفجر\n\nإيه رأيك؟ توقّع عظيم صح؟\n\nيا إمّا تموت بعد صلاة صليتها\nيا إمّا تموت وأنت مفرّط فيها\n\nفإمّا أن تموت مُصلّيًا آخر فرض\nوإمّا أن تموت وأنت تارك له\n\nفاتقِ الله عز وجل في نفسك\nوإياك أن تُفوّت فرضًا واحدًا\n\n*اللهم ارزقنا حسن الخاتمه 🤲🏻♥️*",
    "[voice note] في حاجات مش هينفع تعملها لا حاول حاول على قد ما تقدر تعملها. حاول تكمل كل اللي انت ما عملتهوش بقى واللي لسه ناقص حاول تكمله. وفي اذكار الصباح والمساء ضيف ااا كل واحد لحد الاخر طبعا ماشي؟ ااا ااا الله والحمد لله الذي تواضع كل شيء لعظمته. سبحان الله عدد ما خلق سبحان الله ملء ما خلق لحد الاخر والحمد لله عدد ما خلق والحمد لله ملء ما خلق لحد الاخر."
]


def test_real_forwarded_posts_do_not_ask():
    for message in FORWARDED_NO_ASK:
        assert not ask_shape.asks(message), message[:60]


def test_real_forwarded_posts_do_not_route_to_fatwa():
    for message in FORWARDED_NO_ASK:
        assert fatwa_guard.hint_for(message) == "", message[:60]


def test_a_neutral_reply_to_a_forwarded_post_is_not_blocked():
    for message in FORWARDED_NO_ASK:
        decision = sharia_gate.verdict("ربنا يجعلنا من أهله، جزاك الله خير.", None,
                                       question=message)
        assert not decision["blocked"], message[:60]


def test_the_questions_that_matter_still_ask():
    for question in MUST_ROUTE:
        assert ask_shape.asks(question), question


def test_the_ruling_questions_still_reach_the_books_first_gate():
    for question in MUST_ROUTE:
        decision = sharia_gate.verdict("الصيام واجب على كل مسلم.", None, question=question)
        assert decision["religious"], question
        assert decision["blocked"], question


def test_a_reply_that_rules_is_still_blocked_even_without_a_question():
    decision = sharia_gate.verdict("الصيام واجب على كل مسلم.", None,
                                   question="السلام عليكم ورحمة الله")
    assert decision["blocked"]


def test_the_word_al_hukm_is_not_a_question():
    assert not ask_shape.asks("الحكم لله وحده")
