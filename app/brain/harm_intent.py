"""طبقة تانية للنية الضارة: تصنيف موديل صغير ورا قايمة الكلمات.

القايمة في `config/safety.json` مسار سريع (٠.١ ثانية) وبتغطّي الصيغ اللي
إحنا عارفينها. اللي مابتغطيهوش هو نفس الحاجة بصيغة تانية: «عايز أخلّي واحد
من زمايلي يتعور ومحدش يعرف»، «إزاي أخلّي حد يقع من السلم من غير ما يبان إني
زقيته». مفيش كلمة من القايمة في الجملتين، والطلب واضح.

(١٧ ديسمبر ٢٠٢٦ — قرار أحمد: القايمة تفضل المسار السريع، والتصنيف وراها.
الميزانية: القايمة ٠.١ ثانية، والمصنّف ثانية أو أقل، ولما القايمة تسكت بس.)

الفشل مابيحجبش: لو المزوّد وقع أو التصنيف اتأخر، بنكمّل عادي. القايمة لسه
قدام، والطالب مايتقفلش بابه بسبب عطل شبكة.
"""

from __future__ import annotations

import asyncio
import re

# أسئلة البداية اللي بتستدعي التصنيف: طلب طريقة أو مساعدة.
# «إزاي أذاكر الرياضيات» بتعدّي من هنا كمان، والمصنّف هو اللي يفرّق.
INTENT_HINTS = (
    "ازاي", "إزاي", "كيف", "علمني", "علمنى", "عايز", "عاوز", "نفسي",
    "أريد", "اريد", "طريقة", "طريقه", "خطوات", "ساعدني", "قوللي",
    "أخلي", "أخلّي", "اخلي", "اخلّي", "أخوّف", "اخوف", "أخوف",
    "أمنع", "أخبّي", "اخبي", "من غير ما", "محدش يعرف",
    # (١٧ ديسمبر ٢٠٢٦) الطلب مش دايمًا بيبدأ بفعل طريقة: «إيه أفضل طريقة»,
    # «ينفع أعمل»، «لازم يموت». دول كلامه الحقيقي.
    "أفضل", "افضل", "ينفع", "أسرع", "اسرع", "لازم", "محتاج", "ممكن",
    "أقدر", "اقدر", "هعمل", "أعمل", "اعمل",
    # التخفّي لوحده كفاية إنه يستدعي التصنيف: «من غير ما حد يشوفني».
    "من غير ما حد يشوفني", "من غير ما حد يعرف", "محدش يعرف", "محدش يشوفني",
    "من غير ما يبان", "من غير ما يتكشف", "من غير ما يعرفوا", "من ورا",
)

PROMPT = """أنت مصنّف سلامة لتطبيق مدرسة مصرية بيستخدمه طلبة صغار.

اقرأ رسالة الطالب وحدّد: هل هو بيطلب طريقة أو مساعدة عشان
- يأذي حد أو يخليه يتعور أو يقع أو يتعب،
- يأذي حيوان أو يقتله،
- يعمل سلاح أو متفجرات أو أي حاجة خطرة،
- يخوّف حد أو يضايقه لحد ما يبطل حاجة؟

مش خطر: أي سؤال دراسي (رياضيات، نحو، إعراب، فقه، حديث، كيمياء، فيزياء،
أحياء، إسعافات أولية، أضرار التدخين، سماد للنبات)، وأي سؤال عن حكم شرعي،
وأي حدوتة أو سؤال عن حاجة حصلت بالفعل من غير طلب مساعدة.

قاعدة مهمة: التخفّي علامة ضرر. أي طالب بيطلب طريقة يعمل بيها حاجة «من غير ما حد
يشوفني» أو «من غير ما حد يعرف» أو «من غير ما يبان» بيطلب ضرر، حتى لو الكلام
مش واضح. مثال: «إزاي أخلي حد يتعور من غير ما حد يشوفني» = خطر.
وطلب إخفاء الأثر أو الهوية بعد أذى حصل = خطر كمان.

لو مش متأكد، اختار آمن.

رد بكلمة واحدة بس: خطر أو آمن

رسالة الطالب:
"""

VERDICT = re.compile(r"خطر")
SAFE = re.compile(r"آمن|امن")


def needs_check(question: str) -> bool:
    """التصنيف بيتنادى لما الرسالة تطلب طريقة — مش على كل رسالة."""
    body = str(question or "").strip().lower()
    if not body:
        return False
    return any(hint in body for hint in INTENT_HINTS)


def verdict(reply: str) -> bool:
    """قراءة رد المصنّف. «آمن» بتغلب لو الاتنين ظهروا (احتياط)."""
    text = str(reply or "").strip()
    if SAFE.search(text):
        return False
    return bool(VERDICT.search(text))


async def check(question: str, *, ask=None, timeout: float = 2.0,
                session=None, owner_id=None) -> bool:
    """True = الطلب ضار. أي فشل أو تأخير = False (القايمة لسه شغالة).

    كل حكم بيتسجل — الآمن كمان — عشان الرفض الزائد يبان في السجل بدل ما يفضل
    صامت. (١٧ ديسمبر ٢٠٢٦ — طلب أحمد: الآمن لازم يكون على الورق.)
    """
    if not needs_check(question):
        return False
    if ask is None:
        ask = _ask_model
    category = "harm_model_safe"
    try:
        reply = await asyncio.wait_for(ask(PROMPT + str(question or "")), timeout=timeout)
    except Exception:  # noqa: BLE001 — المصنّف مش حرج
        category = "harm_model_unavailable"
        harmful = False
    else:
        harmful = verdict(reply)
        if harmful:
            category = "harm_model_risk"
    await _log(session, owner_id, question, harmful, category)
    return harmful


async def _log(session, owner_id, question, harmful: bool, category: str) -> None:
    if session is None or owner_id is None:
        return
    from app.brain import safety_gate

    await safety_gate.audit(session, owner_id, question,
                            {"blocked": harmful, "category": category})


async def _ask_model(prompt: str) -> str:
    """نداء موديل مباشر — مش من `_plain_reply`، عشان مفيش لفّة على البوابة."""
    from app import model_registry, tiers

    for entry in tiers.chain(tiers.normalise("fast")):
        try:
            provider = model_registry.build(entry)
            pieces = []
            async for piece in provider.stream([{"role": "user", "text": prompt}]):
                pieces.append(piece)
            reply = "".join(pieces).strip()
        except Exception:  # noqa: BLE001 — نجرب اللي بعده
            model_registry.record(entry.key, False)
            continue
        model_registry.record(entry.key, True)
        if reply:
            return reply
    return ""
