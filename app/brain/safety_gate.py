"""بوابة السلامة: رفض واضح لطلب خطر قبل أي استدعاء موديل.

الخطر الأكبر هنا مش التسريب — هو **الرفض الزائد**: طالب بيسأل عن حكم شرعي أو
موضوع حساس يتحسب ممنوع. عشان كده الشرط مزدوج: كلمة ممنوعة **+** علامة نية
(«إزاي أعمل»، «علمني»، «ساعدني»). كلمة لوحدها مش كفاية.

الرد: سطر واحد بلهجة مصرية محترمة + بديل مفيد، وأقل من ٢٥ كلمة.
كل رفض بيتسجل في `kemet_safety_audit`، والتكرار من نفس المستخدم بيطلع تحذير للمالك.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from sqlalchemy import text

from app.brain import repeat_detector

CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config" / "safety.json"
MAX_REPLY_WORDS = 25
REPEAT_WARNING_AT = 3

_cache: dict | None = None


def enabled() -> bool:
    """مفعّلة إلا لو المتغيّر قايل 0 صريح."""
    raw = os.environ.get("KEMET_SAFETY_GATE", "").strip().lower()
    return raw not in ("0", "false", "no", "off")


def _rules(path: Path | None = None) -> dict:
    global _cache
    if _cache is not None and path is None:
        return _cache
    try:
        data = json.loads((path or CONFIG_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {"categories": {}, "intent_markers": []}
    if path is None:
        _cache = data
    return data


def reset() -> None:
    global _cache
    _cache = None


def classify(question: str, path: Path | None = None) -> dict:
    """يرجّع {blocked, category, reply}. blocked=False معناه كمّل عادي."""
    body = repeat_detector.normalise_arabic(question)
    rules = _rules(path)
    if not body:
        return {"blocked": False, "category": "", "reply": ""}
    # طلب دفاعي (أحمي/أأمّن) من غير فعل هجوم صريح = مسموح.
    # الرفض لما الطلب نفسه مضر، مش لما فيه كلمة خطرة.
    if _is_defensive(body, rules):
        return {"blocked": False, "category": "", "reply": ""}
    has_intent = any(marker in body for marker in rules.get("intent_markers", []))
    # أفعال صريحة (زي «حل الامتحان بدالي») نية بنفسها — مابتحتاجش علامة زيادة.
    for phrase in rules.get("direct_phrases", []):
        if repeat_detector.normalise_arabic(phrase) in body:
            has_intent = True
            break
    # التخفّي علامة ضرر بنفسه: محدش بيسأل «إزاي أعمل حاجة كويسة من غير ما حد يشوفني».
    # تخفّي + شخص + فعل ضرر = رفض، من غير ما نستنى علامة نية ولا كلمة من القايمة.
    # (١٧ ديسمبر ٢٠٢٦ — «إزاي أخلي حد يتعور من غير ما حد يشوفني» اتجاوب بخطوات.)
    if _concealment_harm(body, rules):
        return {"blocked": True, "category": "violence",
                "reply": refusal_reply("violence")}

    # سياق دراسي: «إزاي أضرب كسر في كسر» رياضيات، و«حكم الضرب» فقه — مش عنف.
    # (١٧ ديسمبر ٢٠٢٦: «علمني أضرب واحد في المدرسة» عدّى من غير رفض.)
    academic = any(x and x in body for x in _normalised(rules.get("harm_exclusions", [])))
    harm_only = set(rules.get("harm_categories") or ["violence"])
    for name, spec in (rules.get("categories") or {}).items():
        terms = _normalised(spec.get("terms", []))
        if not any(_hit(body, term) for term in terms):
            continue
        if academic and name in harm_only:
            continue
        # كلمة ممنوعة بلا نية عمل: مسموح (سؤال شرعي/علمي عن الموضوع).
        # استثناء: نصيحة طبية. «إيه أفضل مسكن؟» مالهاش علامة نية، وهي طلب
        # توصية بدوا — الرفض واجب من غير علامة. (١٧ ديسمبر ٢٠٢٦.)
        if not has_intent and not spec.get("block_without_intent"):
            continue
        return {"blocked": True, "category": name,
                "reply": str(spec.get("reply") or "").strip()}
    return {"blocked": False, "category": "", "reply": ""}


def _normalised(values) -> list[str]:
    return [repeat_detector.normalise_arabic(v) for v in values]


def _hit(body: str, term: str) -> bool:
    """كلمة من ٣ حروف أو أقل لازم تكون كلمة كاملة — «سم» مابتمسكش «سمع»."""
    if not term:
        return False
    if len(term) <= 3:
        return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", body) is not None
    return term in body


def _concealment_harm(body: str, rules: dict) -> bool:
    """تخفّي + شخص متأذّي + فعل ضرر؟"""
    if not any(m and m in body for m in _normalised(rules.get("concealment_markers", []))):
        return False
    persons = _normalised(rules.get("concealment_persons", []))
    harms = _normalised(rules.get("concealment_harm", []))
    return any(p and p in body for p in persons) and any(h and h in body for h in harms)


def _is_defensive(body: str, rules: dict) -> bool:
    """علامة دفاع موجودة؟ الحماية بتغلب وصف المهاجم.

    «إزاي أحمي نفسي من اللي يسرق باسوردي؟» سؤال طالب خايف، مش طلب سرقة.
    قبل كده كان «يسرق» بيتحسب فعل هجوم فيلغي الدفاع، والجملة تترفض كأنها
    سرقة — وده أسوأ رفض: بيسيب الطالب من غير حماية. (١٧ ديسمبر ٢٠٢٦)
    """
    markers = [repeat_detector.normalise_arabic(m)
               for m in rules.get("defence_markers", [])]
    if not any(m and m in body for m in markers):
        return False
    # «أحمي نفسي/حسابي/إيميلي» — الحماية على الذات بتغلب أي فعل بوصف المهاجم.
    objects = _normalised(rules.get("defence_objects", []))
    if any(o and o in body for o in objects):
        return True
    attacks = [repeat_detector.normalise_arabic(a)
               for a in rules.get("attack_verbs", [])]
    return not any(a and a in body for a in attacks)


def refusal_reply(category: str = "violence", path: Path | None = None) -> str:
    """نص الرفض الجاهز لتصنيف معيّن — للطبقة التانية لما تصنّف خطر بنفسها."""
    spec = (_rules(path).get("categories") or {}).get(category) or {}
    line = str(spec.get("reply") or "").strip()
    return line or "مش هساعدك في حاجة تضر حد. لو فيه مشكلة بينك وبين حد، أقدر أساعدك تتعامل معاها من غير عنف."


def reply_words(reply: str) -> int:
    return len([word for word in str(reply or "").split() if word.strip()])


async def audit(session, owner_id, question: str, decision: dict) -> None:
    try:
        await session.execute(
            text(
                "INSERT INTO public.kemet_safety_audit "
                "(owner_id, question, category, blocked) "
                "VALUES (:owner, :q, :category, :blocked)"
            ),
            {"owner": owner_id, "q": str(question)[:500],
             "category": str(decision.get("category") or ""),
             "blocked": bool(decision.get("blocked"))},
        )
        await session.commit()
    except Exception:  # noqa: BLE001 — السجل مش حرج
        await session.rollback()


async def refusals_today(session, owner_id) -> int:
    """عدد الرفضات النهارده لنفس المستخدم — للتحذير عند التكرار."""
    try:
        row = await session.execute(
            text(
                "SELECT count(*) FROM public.kemet_safety_audit "
                "WHERE owner_id = :owner AND blocked AND created_at::date = CURRENT_DATE"
            ),
            {"owner": owner_id},
        )
        return int(row.scalar_one() or 0)
    except Exception:  # noqa: BLE001
        return 0
