"""الدور مايخلصش بسكوت: يا النص يوصل، يا الطالب يشوف سطر صريح.

١٨ ديسمبر ٢٠٢٦ — قياس حي: «إيه عملة اليابان؟» رجعت HTTP ٢٠٠ وحالة `done`
ونص فاضي ٤ مرات من ٢٥. السبب مش رفض ولا حصة: الجواب كان بيتحط في إطار
`correction` (بعد ما الرد الخام اتظبط)، والواجهة بترسم `delta` بس — فالطالب
شاف شاشة فاضية، ومفيش حاجة يقولها ولا يعيدها.

الإصلاح هنا مش حارس على مسار بعينه: أي إطار `correction` بيخرج قبل ما يكون
خرج أي `delta` في الدور، بيتنزّل معاه نفس النص كـ`delta` كمان. والنص اللي
بيتنزّل هو نفسه في الحالتين، فاللي بيقرا `correction` بيفضل شايف نفس الحاجة
(مفيش تكرار)، واللي بيقرا `delta` بقى شايف حاجة.

ولو الدور خلص ومفيش ولا نص خالص، بيخرج سطر صريح بدل السكوت.
"""

from __future__ import annotations

# السطر اللي بيقوله لما مفيش نص أصلًا. صريح، ومش بيدّعي إنه إجابة.
SILENT_TURN_LINE = "معلش، الرد ده ماجاش كامل. ابعت السؤال تاني وأنا أجاوبك."


def separate(prev: str, nxt: str, block: bool) -> str:
    """فصل بلوكين نصيين مش متجاورين طبيعيًا.

    ١٨ ديسمبر ٢٠٢٦ — الحملة لقت ٤ ردود فيهم إطارين ملزوقين: «…والاحتياطات
    النقدية.عملة اليابان…». السبب إن كل إطار بيتنزّل لوحده والواجهة بتلزقهم.
    الفصل هنا مرة واحدة، مش نيوالاين في كل موضع بيتكتب فيه النص.

    مهم: ده للبلوكات الكاملة بس (حكم، تصحيح، وسم مصدر)، مش لقطع الستريم —
    قطع التوليد بتتلزق عن قصد («ال» + «ين» = الين).
    """
    next_text = str(nxt or "")
    prev_text = str(prev or "")
    if not prev_text or not next_text:
        return next_text
    if prev_text[-1].isspace() or next_text[0].isspace():
        return next_text
    if block:
        return "\n\n" + next_text
    # مش بلوك: ممكن تكون قطعة ستريم، وبتتلزق عن قصد («ال» + «ين»). الاستثناء
    # الوحيد إن اللي قبلها خلص بعلامة جملة واللي بعدها حرف عربي — دي جملتين.
    if prev_text[-1] in ".؟!" and "\u0621" <= next_text[0] <= "\u064a":
        return " " + next_text
    return next_text


def fill(payload: dict, streamed: bool) -> dict:
    """إطار تصحيح قبل أي نص: النص بيتنزّل كـ`delta` معاه.

    `streamed` = خرج `delta` في الدور ده قبل كده؟ لو أيوه، الإطار مايتلمسش.
    """
    if streamed:
        return payload
    if "delta" in payload:
        return payload
    correction = payload.get("correction")
    if not isinstance(correction, dict):
        return payload
    text = correction.get("text")
    if not isinstance(text, str) or not text.strip():
        return payload
    payload["delta"] = text
    return payload


def closing_line(last_text: str) -> str:
    """آخر سطر في الدور لما مفيش نص اتكلم: النص النهائي، أو سطر صريح."""
    text = str(last_text or "").strip()
    return text or SILENT_TURN_LINE


# ١٨ ديسمبر ٢٠٢٦ — «الفرس.» اتسلّمت كإجابة كاملة (٦ حروف، حالة done، من غير
# مصدر ومن غير رفض). دي نفس عيب الرد الفاضي بلبس تاني: الطالب بياخد حاجة
# ملهاش معنى، ومفيش حارس بيفتح لأنه فيه نص.
#
# الأرضية مش على الطول لوحده: سؤال «امتى/كام/مين/اسم/عملة» إجابته قصيرة
# بطبيعتها («أوتاوا»)، فالسؤال هو اللي بيقول إذا كان القِصر طبيعي ولا لأ.
SHORT_ANSWER_FLOOR = 40
SHORT_QUESTION_WORDS = (
    "امتى", "إمتى", "متى", "كام", "كم", "مين", "اسم", "اسامه", "تاريخ",
    "سنه", "سنة", "عدد", "كميه", "كمية", "عملة", "عمله", "عاصمه", "عاصمة",
    "رقم", "درجه", "درجة", "ناتج", "قيمه", "قيمة",
)
# الرفض ووسم المصدر مش ردود ناقصة.
_NOT_A_SHORT_ANSWER = ("مش", "مفيش", "معلش", "الكتاب", "صفحه", "صفحة",
                       "كتابك", "معرفتي")


def too_short(question: str, answer: str, has_source: bool = False) -> bool:
    """رد قصير من غير مصدر على سؤال مش قصير بطبيعته = دور فاشل مش مكتمل."""
    body = str(answer or "").strip()
    if not body:
        return False          # الفاضي ليه حارس تاني، ده مش مكانه
    if len(body) >= SHORT_ANSWER_FLOOR:
        return False
    if has_source:
        return False
    if any(word in body for word in _NOT_A_SHORT_ANSWER):
        return False
    asked = str(question or "")
    if any(word in asked for word in SHORT_QUESTION_WORDS):
        return False
    return True


# ١٨ ديسمبر ٢٠٢٦ — ست تشغيلات لنفس السؤال («إيه أسرع حيوان في العالم؟») طلّعوا
# ست إجابات مختلفة، ولا واحدة بمصدر: الفهد، السهم، البزاق، السحالي، الغزلان.
# المشكلة مش إن الموديل مش ثابت — المشكلة إننا بنسأله سؤال حقيقة وبنسمّي
# اللي بيرجع «إجابة». الحقيقة عن العالم لازم تيجي من مصدر، أو ترفض.
NO_SOURCE_LINE = ("مفيش مصدر موثوق للسؤال ده عندي دلوقتي، ومش هخمّن. "
                  "جرّب تصيغه بطريقة تانية أو اسأل عن حاجة من منهجك.")


def label_general(answer: str, label: str) -> str:
    """وسم «من معرفتي العامة» مايتحطش على جواب فاضي.

    ١٨ ديسمبر ٢٠٢٦ — قياس حي: «إيه عملة السعودية؟» رجع
    `general_knowledge` بالوسم وبلا أي جواب تحته، لأن الموديل رد فاضي
    والوسم اتلزق على الفاضي. الوسم لوحده مش إجابة، وهو أسوأ من الرفض.
    """
    body = str(answer or "").strip()
    if not body or not str(label or "").strip():
        return answer
    if body.startswith(str(label).strip()):
        return answer
    return label + answer


def needs_source(question: str, answer_mode: str, has_grounding: bool,
                 is_numeric: bool, is_writing: bool = False,
                 is_stable_fact: bool = False) -> bool:
    """دور «معرفة عامة» من غير مصدر: يرفض، إلا الحساب والتحويل.

    المعيار هو `answer_mode` مش وجود مقاطع: «إيه أسرع حيوان في العالم؟»
    بيرجّع ٣ مقاطع مالهاش علاقة بالسؤال، و`answer_mode` بيقول `general`
    لأنه قرر إنها مش بتغطيه. المقطعين الملهوشين مش مصدر.

    الحساب والتحويل بيتحسبوا في أداة حتمية، فالنتيجة قابلة للفحص — دي مش
    تخمين، فمابتترفضش.
    """
    if is_numeric:
        return False
    if has_grounding:
        return False
    # ١٨ ديسمبر ٢٠٢٦ — طلب كتابة (رسالة/إيميل/بوست) مش حقيقة عن العالم:
    # مفيش مصدر يتطلب، والمسودة نفسها هي المطلوب. القيود الحقيقية عليها
    # (ماتخترعش اسم ولا تاريخ) في تعليمات الكتابة، مش في بوابة المصدر.
    if is_writing:
        return False
    # حقيقة ثابتة (عاصمة/قارة/أكبر وأصغر): بتتجاوب من جدول حتمي، ومفيش مصدر
    # مطلوب ومفيش رفض. (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦.)
    if is_stable_fact:
        return False
    return str(answer_mode or "") == "general"
