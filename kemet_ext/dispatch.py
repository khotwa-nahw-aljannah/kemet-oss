"""مسار واحد: رسالة داخلة → مسار سريع → رد، وإلا الموديل.

الترتيب: تصنيف الطلب، وبعدين تنفيذ محلي لو الطلب واضح وممكن. أي حاجة غامضة
بترجع فاضي، واللي فوقنا يعرف يبعتها للموديل. ومفيش رد بيدّعي حاجة مش حصلت.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import (azhari, booksearch, classify, design_intent, mathsteps, memorize,
               settings_intent, task_intent)


@dataclass
class Reply:
    text: str = ""
    handled: bool = False
    capability: str = ""
    artifact: bytes = b""
    mime: str = ""
    notes: list[str] = field(default_factory=list)


MATH_RE = re.compile(r"^[\d\s\.\+\-\*/×÷^()٪%٠-٩]+$")


MAX_MATH_CHARS = 120


def _math_request(text: str) -> Reply | None:
    body = (text or "").strip()
    if len(body) > MAX_MATH_CHARS:
        return None
    if not MATH_RE.match(body) or not re.search(r"[\d٠-٩]", body):
        return None
    try:
        out = mathsteps.solve(body)
    except Exception:  # noqa: BLE001 — أي فشل حسابي = مش مسار سريع
        return None
    return Reply(text="\n".join(out["steps"]), handled=True, capability="math")


def _irab_request(text: str) -> Reply | None:
    if not any(word in (text or "") for word in ("إعراب", "اعراب", "أعرب", "اعرب")):
        return None
    sentence = re.sub(r".*(إعراب|اعراب|أعرب|اعرب)\s*", "", text or "").strip(" :،؟")
    if not sentence:
        return Reply(text="ابعتلي الجملة وأنا أعربها كلمة كلمة.", handled=True,
                     capability="irab")
    lines = azhari.irab_lines(sentence)
    if not lines:
        return None
    return Reply(text="\n".join(lines) + "\n(تقطيع أوّلي بثقة — مش حكم نهائي)",
                 handled=True, capability="irab")


RECITE_RE = re.compile(r"(?:^|\s)(تسميع|سمّعني|سمعني|اختبرني|اختبرني في)(?:\s|$|:|،)")


def _recite_request(text: str, book: booksearch.Book | None) -> Reply | None:
    """تسميع بأمر صريح بس: «احفظلي موعد الدكتور» مش تسميع."""
    if not RECITE_RE.search(text or ""):
        return None
    if book is None:
        return Reply(text="ابعتلي النص اللي عايز تسمّعه وأنا أختبرك.", handled=True,
                     capability="memorize")
    return Reply(text=memorize.cue(book.pages[0].text if book.pages else ""),
                 handled=True, capability="memorize")


def _book_request(text: str, book: booksearch.Book | None) -> Reply | None:
    if book is None or not any(word in (text or "") for word in ("الكتاب", "كتبي", "الملف")):
        return None
    if not any(word in (text or "") for word in ("دوّر", "دور", "فين", "ابحث", "موضع")):
        return None
    return Reply(text=booksearch.answer(book, text), handled=True, capability="book")


def _tutor_request(text: str, person_id: str = "", tutor_store=None) -> Reply | None:
    """طلب درس برمجة صريح: نعرض الدرس الجاي بالعربي. أي حاجة تانية للموديل."""
    from . import tutor_path

    answer = tutor_path.reply_for(text, person_id, tutor_store)
    if not answer:
        return None
    return Reply(text=answer, handled=True, capability="tutor")


def handle(text: str, *, store=None, book: booksearch.Book | None = None,
           settings=None, person_id: str = "", tutor_store=None) -> Reply:
    """المسار السريع. رد فاضي = سيبها للموديل."""
    route = classify.route(text)

    # «خليها إنجليزي» / «المظهر غامق»: أمر إعداد واضح، مش سؤال.
    change_text = settings_intent.handle(text, settings, person_id)
    if change_text:
        return Reply(text=change_text, handled=True, capability="settings")

    # المهام الأول: «احفظلي موعد» مهمة، مش تسميع.
    task_shaped = route["capability"] == "tasks" or task_intent.parse(text).kind != "none"
    if store is not None and task_shaped:
        from .assistant import handle as task_handle

        answer = task_handle(text, store)
        if answer:
            return Reply(text=answer, handled=True, capability="tasks")

    # تنفيذ متتابع: كل مسار بيتنادى لوحده، مش كله قبل ما نختار.
    for make in (lambda: _math_request(text),
                 lambda: _irab_request(text),
                 lambda: _book_request(text, book),
                 lambda: _recite_request(text, book),
                 lambda: _tutor_request(text, person_id, tutor_store)):
        reply = make()
        if reply is not None:
            return reply

    if design_intent.is_design_request(text):
        result = design_intent.handle(text)
        return Reply(text=result.caption, handled=True, capability="design",
                     artifact=result.data, mime=result.mime)

    return Reply(text="", handled=False, capability=route["capability"],
                 notes=["مش مسار سريع — للموديل"])
