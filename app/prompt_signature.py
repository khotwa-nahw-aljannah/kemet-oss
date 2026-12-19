"""توقيع البرومبت: أي نسخة من التعليمات هي اللي ردّت.

بيستخدم أقسام `policy_sections` (بند ١٥) وبيطلع بصمة قصيرة للنسخة كلها +
بصمة لكل قسم، عشان نعرف من `/health` إيه اللي اتغيّر بين رفعتين.
"""

from __future__ import annotations

import hashlib

from app.brain import policy_sections, prompts


def sections(text: str | None = None) -> dict[str, str]:
    return policy_sections.versions(text or prompts.SYSTEM_PROMPT)


def version(text: str | None = None) -> str:
    marks = sections(text)
    joined = "|".join(f"{name}:{value}" for name, value in marks.items())
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:12]


def payload(text: str | None = None) -> dict:
    return {"version": version(text), "sections": sections(text)}
