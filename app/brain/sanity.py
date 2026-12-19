"""فحص إن ملفات app/brain فيها الدوال اللي المفروض تكون فيها.

(١٦ ديسمبر ٢٠٢٦) حصل مرتين في يوم واحد إن سكربت دفع كتب محتوى ملف فوق ملف
تاني (retrieval.py بقى نسخة من rag_chat.py). الاستيراد بينجح، والدالة الناقصة
بتظهر كـAttributeError وقت الطلب، والاسترجاع بيرجع صفر بهدوء. الفحص ده
بيمسك الحالة دي في /health.
"""

from __future__ import annotations

from pathlib import Path

EXPECTED = {
    "retrieval.py": "async def search(",
    "rag_chat.py": "async def retrieve(",
    "curriculum.py": "def lesson_files(",
    "turn_limits.py": "MAX_TURN_SECONDS",
    "internal_docs.py": "async def seed(",
    "provider_quota.py": "def exhausted(",
    "turn_debug.py": "def note(",
}

BASE = Path(__file__).resolve().parent


def check() -> dict[str, str]:
    """{اسم الملف: 'ok'} أو {اسم الملف: 'ناقص: <العلامة>'}."""
    result: dict[str, str] = {}
    for name, marker in EXPECTED.items():
        target = BASE / name
        try:
            body = target.read_text(encoding="utf-8")
        except OSError:
            result[name] = "مش موجود"
            continue
        result[name] = "ok" if marker in body else f"ناقص: {marker}"
    return result


def all_ok() -> bool:
    return all(value == "ok" for value in check().values())
