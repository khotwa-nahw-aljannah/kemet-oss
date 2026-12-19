"""محاكي كيميت: اللي المستخدم هيشوفه بالحرف، من غير سيرفر ولا تسجيل دخول.

المشكلة اللي الملف ده بيحلها: الهارنس كان بينادي المزوّد بالسؤال لوحده، فكان
بيقيّس الموديل مش كيميت — من غير برومبت كيميت، ولا الحُرّاس (فتوى، سعر، حقن،
واجب، مدرس، أمانة)، ولا المهارات، ولا طبقة التحقق بعد الرد.

`answer()` بتبني نفس الرسائل اللي `/chat/stream` بيبعتها، وبتاخد رد الموديل
وتمشّيه على نفس دوال التصحيح، وترجّع النص النهائي + سطر المصدر.

الاختبارات بتقارن الرسائل اللي هنا بالرسائل اللي مسار الشات بيبعتها فعلًا،
عشان أي انحراف يبان فورًا.
"""

from __future__ import annotations

import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))


def build_messages(text: str, history: list[str] | None = None, tier: str | None = None) -> list[dict]:
    """نفس ترتيب `/chat/stream`: النص، المهارات، الحُرّاس، التصعيد، الميزانية."""
    from app import skills as skills_module
    from app import tool_executor
    from app import tiers
    from app.brain import (
        authority, certainty_guard, dispute, fatwa_guard, homework_guard,
        capability_limits, conversation_flow, depth_balance, identity,
        injection_shield, price_guard, repeat_guard, request_clarity,
        student_signals, student_tone, token_budget,
    )

    question = str(text or "")
    body, _removed = injection_shield.neutralise(question)
    # شخصية كيميت: نفس رسالة النظام اللي /chat/stream بيبعتها قبل رسالة المستخدم.
    messages: list[dict] = [identity.system_message(), {"role": "user", "text": body}]

    skills_block = skills_module.prompt_block_cached(bridges=sorted(tool_executor.TOOLS))
    if skills_block:
        messages.insert(0, {"role": "system", "text": skills_block})

    for hint in (
        authority.hint_for(question),
        repeat_guard.hint_for(question, list(history or [])),
        dispute.hint_for(question),
        fatwa_guard.hint_for(question),
        price_guard.hint_for(question),
        certainty_guard.hint_for(question),
        injection_shield.hint_for(question),
        homework_guard.hint_for(question),
        request_clarity.hint_for(question),
        depth_balance.hint_for(question),
        *student_signals.hints(question),
        student_tone.hint_for(question),
        conversation_flow.hint_for(question, list(history or [])),
        capability_limits.hint_for(question),
    ):
        if hint:
            messages.insert(0, {"role": "system", "text": hint})

    chosen = tiers.normalise(tier)
    if chosen != "deep":
        messages.insert(0, {"role": "system", "text": tiers.ESCALATION_HINT})

    return token_budget.fit(messages)


async def answer(provider, text: str, history: list[str] | None = None,
                 tier: str | None = None) -> dict:
    """يرجّع {text, source, correction} — النص اللي المستخدم بيشوفه فعلًا."""
    from app.api import _chat_reply_correction
    from app.brain import source_line

    messages = build_messages(text, history, tier)
    chunks: list[str] = []
    async for piece in provider.stream(messages):
        chunks.append(piece)
    reply = "".join(chunks)

    correction = _chat_reply_correction(reply, text, "")
    shown = reply
    correction_text = ""
    if correction:
        correction_text = correction.get("text") or ""
        if correction_text:
            shown = reply + "\n" + correction_text

    return {
        "text": shown,
        "source": source_line.payload(source_line.MODEL),
        "correction": correction_text,
    }


class KemetProvider:
    """مزوّد بيستخدم محاكي كيميت: نفس الرسائل ونفس التصحيح."""

    def __init__(self, inner, history: list[str] | None = None, tier: str | None = None):
        self.inner = inner
        self.history = list(history or [])
        self.tier = tier

    async def stream(self, turns):
        question = turns[0]["text"] if isinstance(turns[0], dict) else turns[0].content
        result = await answer(self.inner, question, self.history, self.tier)
        yield result["text"]
