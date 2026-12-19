"""نقطة واحدة لتنفيذ أي أداة من التطبيق.

سبب وجود الملف: رسائل الخطأ العربية كانت مكتوبة ومختبرة في
`kemet_ext/tool_replies.py`، لكن مفيش مسار في التطبيق بيمرّر ردود الأدوات
منها. أي كود جديد بيستخدم أداة لازم يعدّي من هنا، فمفيش استثناء إنجليزي
بيروح للطالب.

القاعدة: النجاح والفشل بيرجعوا بنفس الشكل — `{"ok", "service", "message"}`
و`technical` محفوظ للسجل مش للطالب.
"""
from __future__ import annotations

from typing import Any

from kemet_ext import tool_replies


def run_tool(
    backend: Any,
    *,
    grant_id: str,
    service: str,
    action: str,
    payload: dict | None = None,
) -> dict:
    """ينفّذ الأداة ويرجّع رد عربي موحّد. مابيرميش استثناء للطالب أبدًا."""
    return tool_replies.call_tool(
        backend, grant_id, service, action, payload=payload
    )


def user_text(result: dict) -> str:
    """الجملة اللي الطالب بيشوفها من رد أداة."""
    return str((result or {}).get("message") or "حصلت مشكلة مؤقتة، جرّب تاني")


def technical_text(result: dict) -> str:
    """النص التقني للسجل فقط. مابيتعرضش للطالب."""
    return str((result or {}).get("technical") or "")


async def run_read_tool(name: str, payload: dict | None = None) -> dict:
    """تنفيذ أداة قراءة حقيقية، وردها عربي موحّد.

    أي فشل (`ToolError` أو غيره) بيتحوّل لرسالة عربية للمستخدم، والنص
    التقني بيتحفظ لوحده في `technical` — مابيوصلش للطالب أبدًا.
    """
    from app import tool_executor

    try:
        data = await tool_executor.execute(name, payload or {})
    except tool_executor.ToolError as exc:
        # رسالة الأداة نفسها مكتوبة بالعربي وبتقول السبب بالظبط، فبنعرضها زي
        # ما هي بدل ما نستبدلها برسالة عامة.
        return {
            "ok": False,
            "service": "kemet",
            "message": str(exc),
            "technical": f"{name}: {type(exc).__name__}: {exc}",
            "known": True,
        }
    except Exception as exc:  # noqa: BLE001 — أي عطل تاني بياخد نفس المسار
        result = tool_replies.reply(ok=False, service="kemet", exc=exc)
        result["technical"] = f"{name}: {type(exc).__name__}: {exc}"
        return result
    result = tool_replies.reply(ok=True, service="kemet", data=data)
    # سقف مخرجات الأداة: نص أطول من ٨٠٠٠ حرف بيتقص وبيتقال إنه اتقص.
    from app.brain import turn_limits

    result["message"] = turn_limits.cap_tool_text(str(data.get("text") or "تم"))
    # الأداة اللي بتقول «مفيش نتيجة» لازم العلم ده يوصل للمستدعي: الرسالة لوحدها
    # («ملقيتش فتوى…») مش كفاية عشان نفرّق بين فتوى لقيتها وأداة رجعت فاضية.
    if "found" in data:
        result["found"] = bool(data["found"])
    return result
