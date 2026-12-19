"""أوامر تصحيح الذاكرة النصية: شغالة على أي قناة (واتساب/تيليجرام/ويب)."""

from __future__ import annotations

import re

# الفاصل لازم يكون علامة صريحة. «ل» لوحدها كانت بتقسم «القهوة» غلط:
# القديم بقى «ا» والجديد «قهوة → الشاي». علامة السهم بس أو كلمة «إلى».
CORRECT = re.compile(r"^\s*صحّح\s*[:：]\s*(.+?)\s*(?:->|=>|→|\sإلى\s)\s*(.+?)\s*$")
FORGET = re.compile(r"^\s*(?:انس[ىي]|امسح من ذاكرتك)\s*[:：]?\s*(.+?)\s*$")
RELATE = re.compile(r"^\s*اربط\s*[:：]\s*(.+?)\s*(?:->|=>|→)\s*(.+?)\s*"
                    r"(?:->|=>|→)\s*(.+?)\s*$")


def parse(text: str) -> dict | None:
    """None لو مش أمر ذاكرة."""
    body = str(text or "")
    match = CORRECT.match(body)
    if match:
        return {"action": "correct", "old": match.group(1), "new": match.group(2)}
    match = RELATE.match(body)
    if match:
        return {"action": "relate", "subject": match.group(1),
                "relation": match.group(2), "object": match.group(3)}
    match = FORGET.match(body)
    if match:
        return {"action": "forget", "needle": match.group(1)}
    return None


async def apply(session, user_id: str, command: dict) -> str:
    """بينفّذ الأمر ويرجّع قسيمة قصيرة."""
    from app.brain import assistant_memory

    if command["action"] == "correct":
        result = await assistant_memory.correct(session, user_id,
                                                command["old"], command["new"])
        if result["removed"]:
            return f"صحّحتها: شلت «{command['old']}» وحفظت «{result['saved']}»."
        return f"مفيش حقيقة فيها «{command['old']}» — حفظت «{result['saved']}» بدالها."
    if command["action"] == "relate":
        from app.brain import entity_memory

        made = await entity_memory.relate(session, user_id, command["subject"],
                                          command["relation"], command["object"])
        return (f"سجلتها: {made['subject']} ← {made['relation']} ← {made['object']} "
                f"(تأكيد {made['confirmations']}).")
    removed = await assistant_memory.forget(session, user_id, command["needle"])
    if not removed:
        return f"مفيش حاجة في ذاكرتي فيها «{command['needle']}»."
    return f"شلت {removed} حقيقة فيها «{command['needle']}»."
