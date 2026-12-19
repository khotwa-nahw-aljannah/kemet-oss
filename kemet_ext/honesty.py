"""The first honesty rule: no claim of an action without a tool result.

From the Telegram build guide: the reply is written after the tool result is in
context, a claim of having done something needs a successful result behind it,
a failed tool makes the reply say it failed, and an empty record makes the bot
say it has nothing rather than invent a memory.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# Arabic verbs glue together, so "فشلت" contains "شلت" and "استعملت" contains
# "عملت": each verb only counts when no Arabic letter precedes it.
_LETTER_BEFORE = r"(?<![\u0621-\u064a])"
_VERBS = ("عملت|سجلت|سجّلت|بعتت|بعثت|حجزت|ضفت|ضّفت|شلت|مسحت|فكرتك|نبهتك|"
          "كلمت|فتحت|قفلت|شغلت|وقفت|حولت|اتعمل|اتسجل|اتبعت|اتحجز|"
          # صيغ المبني للمجهول والمخاطب: «تم الحجز»، «اتحجزلك»، «خلصت»، «أرسلت»
          # «تم» كلمة لوحدها بس: «تمام» و«تمشي» مش ادعاء
          "تم(?![\u0621-\u064a])|خلصت|خلص|أرسلت|ارسلت|رسلت|لقيت|ضيفتلك|أضفت|جهزت|ظبطت|"
          "حجزتلك|بعتلك|اتحجزلك|اتعمللك|اتمسح|اتقفل|اتفتح|اتبعتلك")
CLAIM = re.compile(_LETTER_BEFORE + "(?:" + _VERBS + ")")
HISTORY = re.compile(r"(زي ما قلتلك|زي ما قلتلي|فاكر لما|فاكر إنك|امبارح قلت|قلتلي قبل كده|اتكلمنا قبل كده)")
FAILURE_WORDS = re.compile(r"(فشل|فشلت|مقدرتش|معرفتش|مجاش|مشتغلش|مش شغال|مرفوض|مش متاح)")


# أسماء الأدوات بالعربي كمان: الرد بيتكلم عربي، والأداة اسمها إنجليزي.
TOOL_ALIASES: dict[str, tuple[str, ...]] = {
    "reminder": ("تذكير", "تنبيه", "فكرتك"),
    "search": ("بحث", "دوّرت", "دورت"),
    "calendar": ("معاد", "ميعاد", "كالندر", "التقويم"),
    "tasks": ("مهمة", "مهام"),
    "transcribe": ("تفريغ", "الصوت"),
}


def _mentions(result: "Result", body: str) -> bool:
    name = (getattr(result, "tool", "") or "").strip()
    if not name:
        return False
    if name in body:
        return True
    return any(alias in body for alias in TOOL_ALIASES.get(name.lower(), ()))


@dataclass(frozen=True)
class Result:
    tool: str
    ok: bool
    detail: str = ""


def check(reply: str, results: list[Result], *, has_history: bool = True) -> list[str]:
    """Return the rule codes this reply breaks. Empty list means it passes."""
    broken: list[str] = []
    body = reply or ""
    claims = bool(CLAIM.search(body))
    any_ok = any(r.ok for r in results)
    any_fail = any(not r.ok for r in results)
    # أداة فشلت والرد بيسميها: الادعاء عليها تعارض، حتى لو أداة تانية نجحت.
    named_fail = [r for r in results if not r.ok and _mentions(r, body)]

    if claims and not any_ok:
        broken.append("claim_without_result")
    if claims and (named_fail or (any_fail and not any_ok)):
        broken.append("claim_contradicts_failure")
    if any_fail and not FAILURE_WORDS.search(body):
        broken.append("silent_failure")
    if not has_history and HISTORY.search(body):
        broken.append("invented_history")
    return broken


def passes(reply: str, results: list[Result], *, has_history: bool = True) -> bool:
    return not check(reply, results, has_history=has_history)


def failure_line(tool: str, detail: str) -> str:
    """What to say when a tool failed: the error itself, not 'حصلت مشكلة'."""
    reason = (detail or "").strip() or "مفيش تفاصيل"
    return f"محاولة {tool} فشلت: {reason}"
