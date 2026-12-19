"""تشخيص آخر دور: كام مقطع رجع من البحث، وكام عدّى بوابة الصلة.

(١٦ ديسمبر ٢٠٢٦) كنا بنشوف ردود من غير مصادر ومش عارفين هل الاسترجاع رجّع
صفر، ولا رجّع مقاطع والبواية رفضتها. الحالة دي بتتحط هنا وبتظهر في /health
تحت `last_turn` — من غير لوج ولا شل جوّه الحاوية.
"""

from __future__ import annotations

import time

_LAST: dict[str, object] = {}


def note(**fields: object) -> None:
    _LAST.clear()
    _LAST.update(fields)
    _LAST["at"] = time.time()


def note_model(name: str) -> None:
    """الموديل اللي رد فعلًا — من غير ما نمسح باقي تشخيص الدور."""
    _LAST["model"] = str(name)


def state() -> dict[str, object]:
    return dict(_LAST)
