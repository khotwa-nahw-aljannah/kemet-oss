"""إصدارات البرومبت والبوابات — مربوطة بالكوميت، مش بعدّاد حد يفتكر يزوّده.

المواصفات (v1.4 §4) بتقول: أي تغيير في `identity.py` أو `reply_hygiene` أو
`answer_gate` أو `claim_ledger` أو `rag_chat` أو رسالة النظام يخلّي صفوف الكاش
القديمة «مش من نفس الإصدار» فتبقى miss. الاعتماد على رقم يزوّده إنسان معناه
إن يوم ينسى، فالكاش يخدم إجابة اتبنت ببوابات تانية.

فالافتراضي: الكوميت اللي العملية اتكتبت منه (نفس اللي `/health` بيقراه).
وفيه تجاوز صريح للتجارب المحلية بس.
"""

from __future__ import annotations

import os

from app.main import _build_commit

# الملفات اللي تغييرها معناه إن أي صف كاش قديم مايتخدمش.
GATE_FILES = ("app/brain/identity.py", "app/brain/reply_hygiene.py",
              "app/brain/answer_gate.py", "app/brain/claim_ledger.py",
              "app/brain/rag_chat.py", "app/brain/prompts.py")


def _commit() -> str:
    return _build_commit()


def prompt_version() -> str:
    """إصدار رسالة النظام: الكوميت، أو تجاوز صريح للتجارب."""
    override = str(os.environ.get("KEMET_PROMPT_VERSION", "")).strip()
    return override or _commit()


def gate_version() -> str:
    """إصدار البوابات: نفس الكوميت (أي نشر بيغيّرها)، أو تجاوز صريح."""
    override = str(os.environ.get("KEMET_GATE_VERSION", "")).strip()
    return override or _commit()


def cache_row_is_current(row: dict) -> bool:
    """صف الكاش من نفس إصدار البوابات والبرومبت؟ لو لأ، هو miss."""
    if not row:
        return False
    return (str(row.get("prompt_version") or "") == prompt_version()
            and str(row.get("gate_version") or "") == gate_version())
