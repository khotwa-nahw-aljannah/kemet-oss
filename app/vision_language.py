"""طبقة اللغة لقراءة الصور: الرؤية المجانية بتشوف بالإنجليزي، والطالب بيسأل بالعربي.

قياس حي ١٨ ديسمبر ٢٠٢٦ على Moondream عبر Workers AI:

- سؤال إنجليزي: إجابات صحيحة وسريعة ("red" في ٣٧٥ مللي،
  "The red shape is a circle." في ٣٤٠ مللي).
- سؤال عربي: رد بيكرّر السؤال كأنه إجابة ("يجب أطول أخرى للأعمدة. قولي لونه.")،
  وطلب الإجابة بالعربي رجّع "Red" و"١".

فالرؤية تفضل إنجليزي، والعربي بيتم في طبقة النص: ترجمة السؤال، ثم صياغة
الإجابة من وصف قصير — والوصف هو المصدر الوحيد، فمفيش اختراع.
"""

from __future__ import annotations

import asyncio

TRANSLATE_SECONDS = 6.0
ANSWER_SECONDS = 8.0

TRANSLATE_SYSTEM = (
    "Translate the student's question into English, keeping every specific "
    "detail (colours, numbers, labels, what to compare). If it is already "
    "English, repeat it unchanged. Output only the translated question."
)

ANSWER_SYSTEM = (
    "أنت مساعد دراسي مصري. الطالب سأل سؤالًا عن صورة، وموديل الرؤية شاف الصورة "
    "ووصفها بالإنجليزي. اكتب إجابة قصيرة بالعربي اعتمادًا على الوصف فقط. "
    "لو الوصف مافيهوش إجابة واضحة، قول إن الصورة مش واضحة كفاية، وما تخترعش "
    "أي تفصيل مش في الوصف."
)


async def _ask(messages: list[dict], *, session, timeout: float) -> str:
    """نداء نصي واحد على سلسلة المزوّدين المجانية، بمهلة، وبلا تسريب أسرار."""
    from app.brain.provider_pool import get_pool

    lease = await get_pool().lease(need="chat", session=session,
                                   timeout_seconds=timeout)
    text = ""
    ok = False
    try:
        async def _collect() -> None:
            nonlocal text
            async for piece in lease.provider.stream(messages):
                text += piece

        await asyncio.wait_for(_collect(), timeout=timeout)
        ok = bool(text.strip())
    finally:
        await lease.done(ok)
    return text.strip()


async def english_question(question: str, *, session=None,
                           timeout: float = TRANSLATE_SECONDS) -> str:
    """السؤال بالإنجليزي، أو نص فاضي لو الترجمة وقعت (ساعتها المسار بيتخطى)."""
    text = str(question or "").strip()
    if not text:
        return ""
    try:
        return await _ask([{"role": "system", "text": TRANSLATE_SYSTEM},
                           {"role": "user", "text": text}],
                          session=session, timeout=timeout)
    except Exception:  # noqa: BLE001 — مفيش ترجمة = مفيش مسار رؤية أصلي
        return ""


async def arabic_answer(question: str, observation: str, *, session=None,
                        timeout: float = ANSWER_SECONDS) -> str:
    """الإجابة العربية من وصف إنجليزي قصير. نص فاضي لو الصياغة وقعت."""
    seen = str(observation or "").strip()
    if not seen:
        return ""
    try:
        return await _ask([
            {"role": "system", "text": ANSWER_SYSTEM},
            {"role": "user", "text": f"سؤال الطالب: {str(question or '').strip()}\n\n"
                                     f"وصف الصورة: {seen}"},
        ], session=session, timeout=timeout)
    except Exception:  # noqa: BLE001
        return ""
