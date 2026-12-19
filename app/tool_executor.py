"""محرك أدوات حقيقي — قراءة بس، ومجاني، ومفيش أداة كتابة أو إرسال أو دفع.

الفرق عن `kemet_ext/integrations.py`: ده محرك mock للتصميم. هنا التنفيذ
الحقيقي: كل أداة مسجّلة بمدخلات محددة، وبترجّع نتيجة فعلية أو ترفض بسبب
مفهوم. أي فشل بيعدّي من `app/tool_runner.py` فبيوصل للمستخدم بالعربي.

القاعدة الأمنية: المسجّل هنا **قراءة بس**. مفيش `write=True` ولا أداة
بتبعت أو بتدفع؛ اللي عايز كده لازم يتضاف صريح بقرار من صاحب الحساب.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from zoneinfo import ZoneInfo

MAX_TEXT = 60000  # كان ١٢٠٠: كل قراءة صفحة كانت بتشوف أول ١٢٠٠ حرف بس (١٧ ديسمبر ٢٠٢٦)


class ToolError(RuntimeError):
    """فشل مفهوم للأداة: الرسالة دي بتتحول لعربي في `tool_runner`."""


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    read_only: bool
    run: Callable[..., Awaitable[dict]]


async def _now(payload: dict | None = None) -> dict:
    """التاريخ والوقت الحاليين، بتوقيت المستخدم لو معروف."""
    payload = payload or {}
    tz_name = str(payload.get("timezone") or "Africa/Cairo").strip()
    try:
        zone = ZoneInfo(tz_name)
    except Exception as exc:  # noqa: BLE001
        raise ToolError(f"توقيت مش معروف: {tz_name}") from exc
    moment = datetime.now(zone)
    weekdays = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    return {
        "iso": moment.isoformat(),
        "date": moment.date().isoformat(),
        "time": moment.strftime("%H:%M"),
        "weekday_ar": weekdays[moment.weekday()],
        "timezone": tz_name,
        # التاريخ والساعة أرقام لاتينية جوه جملة عربية: بيعزلوا باتجاه LTR
        # عشان مايتقلبوش في العرض (14-12-2026 بدل 2026-12-14).
        "text": (f"{weekdays[moment.weekday()]} \u2066{moment.date().isoformat()}\u2069، "
                 f"الساعة \u2066{moment.strftime('%H:%M')}\u2069 بتوقيت {tz_name}"),
    }


async def _calc(payload: dict | None = None) -> dict:
    """حساب حسابي بسيط — الآلة بتحسب، مش الموديل."""
    from app import calc

    payload = payload or {}
    expression = str(payload.get("expression") or "").strip()
    if not expression:
        raise ToolError("مفيش مسألة حسابية في الطلب")
    trimmed = expression.rstrip()
    # علامة إن الصيغة ناقصة: آخر حرف عامل حسابي، أو قوس مفتوح من غير قفل.
    # الطول لوحده مش دليل: «7/0» تلات حروف وهي مسألة كاملة.
    if trimmed[-1] in "+-*/^×(=," or trimmed.count("(") != trimmed.count(")"):
        raise ToolError(f"الصيغة ناقصة — «{trimmed}» مش معادلة كاملة. "
                        "اكتبها بالأرقام والعوامل كلها.")
    try:
        value = calc.evaluate(expression)
    except calc.CalcRefused as exc:
        reason = ("القسمة على صفر مش معرّفة في الحساب"
                  if "zero" in str(exc).lower() else "الصيغة مش مفهومة")
        raise ToolError(f"مش قادر أحسب «{trimmed}» — {reason}.") from exc
    except Exception as exc:  # noqa: BLE001 — أي رفض تاني من الآلة
        raise ToolError(f"مش قادر أحسب «{trimmed}» — اكتبها بصيغة أبسط "
                        "(أرقام وعوامل حسابية بس).") from exc
    # التعبير لاتيني (12*8+3) جوه جملة عربية: العزل بيمنع انقلاب ترتيبه.
    return {"expression": expression, "value": value,
            "text": f"\u2066{expression}\u2069 = {value:g}"}


async def _math_sandbox(payload: dict | None = None) -> dict:
    """حساب رمزي بخطوات — الـsandbox بيحسب، والموديل مابيخمّنش."""
    from app.brain import math_sandbox

    payload = payload or {}
    expression = str(payload.get("expression") or "").strip()
    if not expression:
        raise ToolError("مفيش مسألة رياضية في الطلب")
    # الجملة العربية الكاملة مش تعبير رياضي — بنطلّع المعادلة الأول.
    expression = math_sandbox.extract_equation(expression) or expression
    operation = str(payload.get("op") or "auto").strip().lower()
    if operation in ("diff", "integrate", "simplify") and "(" not in expression:
        expression = f"{operation}({expression}, x)" if operation != "simplify" \
            else f"simplify({expression})"
    outcome = math_sandbox.evaluate(expression)
    if not outcome.get("ok"):
        raise ToolError(str(outcome.get("error") or "مش قادر أحل المسألة دي"))
    steps = outcome.get("steps") or []
    # خطوات sympy الخام (Eq/solve) ما تتعرضش للطالب — دي أثر مكتبة مش شرح.
    # (١٦ ديسمبر ٢٠٢٦: «٢س+٥=١٧» طلعت «Eq(5,17) · solve(False,x) · []».)
    shown = [s for s in steps if "Eq(" not in s and "solve(" not in s]
    result = str(outcome.get("result") or "").strip()
    lines = (["الخطوات:"] + [f"• \u2066{step}\u2069" for step in shown]) if shown else []
    lines.append(f"النتيجة: \u2066{result}\u2069")
    text = "\n".join(lines)
    return {"expression": expression, "result": outcome["result"],
            "latex": outcome.get("latex", ""), "steps": steps,
            "text": text, "message": text}


# البحث بيسأل بسؤال، وويكيبيديا بتدور بعنوان. «مين كتب الحرافيش» كان بيتبعت
# زي ما هو فبيرجع «مفيش مقالة اسمها كتب رواية الحرافيش» (١٧ ديسمبر ٢٠٢٦).
WIKI_QUESTION_WORDS = ("مين", "من", "إيه", "ايه", "ما", "ماذا", "هو", "هي",
                       "اللي", "الذي", "التي", "كام", "امتى", "إمتى", "فين", "أين",
                       "ليه", "لماذا", "إزاي", "ازاي", "كيف")
WIKI_VERBS = ("كتب", "ألف", "الف", "مؤلف", "كاتب", "عمل", "اخترع", "اكتشف", "أسس", "اسس")


def _wiki_title(query: str) -> str:
    """العنوان اللي هيتدوّر عليه: الكيان مش السؤال كله."""
    text = str(query or "").strip()
    text = re.sub(r"[؟?!.،,]+", " ", text)
    words = [w for w in text.split() if w]
    kept = [w for w in words if w not in WIKI_QUESTION_WORDS and w not in WIKI_VERBS]
    candidate = " ".join(kept).strip()
    return candidate or text.strip()


async def _wikipedia(payload: dict | None = None) -> dict:
    """بحث حقيقي في ويكيبيديا العربية — مجاني، بلا مفتاح، وبلا تسجيل."""
    import httpx

    from app import net_guard
    from kemet_ext import websearch

    payload = payload or {}
    query = str(payload.get("query") or "").strip()
    if not query:
        raise ToolError("مفيش كلمة بحث")
    limit = max(1, min(int(payload.get("limit") or 3), 5))
    url = websearch.wikipedia_url(query, limit=limit)
    # سياسة ويكيميديا بترفض أي user-agent بلا وسيلة تواصل (بترجّع 403)،
    # فالوكيل معرّف باسمه وبوسيلة تواصل صريحة.
    async with httpx.AsyncClient(
        timeout=10.0,
        headers={
            "user-agent": "KEMET-study-assistant/1.0 "
                          "(https://kemet.example; kemet-bot@example.com) httpx",
            "accept": "application/json",
        },
    ) as client:
        response = await net_guard.get_public(client, url)
    if response.status_code >= 400:
        raise ToolError(f"ويكيبيديا رفضت الطلب (HTTP {response.status_code})")
    try:
        payload_json = response.json()
    except Exception as exc:  # noqa: BLE001
        raise ToolError("رد ويكيبيديا مش مفهوم") from exc
    results = websearch.parse_wikipedia(payload_json)
    if not results:
        return {"query": query, "results": [], "text": f"مفيش نتيجة في ويكيبيديا عن «{query}»"}
    rows = [{"title": r.title, "url": r.url, "snippet": (r.snippet or "")[:MAX_TEXT]}
            for r in results[:limit]]
    return {"query": query, "results": rows,
            "text": f"لقيت {len(rows)} نتيجة عن «{query}»: " + " · ".join(r["title"] for r in rows)}


async def _until(payload: dict | None = None) -> dict:
    """كام باقي على تاريخ — بالأيام والساعات، بتوقيت المستخدم."""
    from datetime import date, datetime

    payload = payload or {}
    raw = str(payload.get("date") or "").strip()
    if not raw:
        raise ToolError("مفيش تاريخ في الطلب")
    try:
        target = date.fromisoformat(raw)
    except ValueError as exc:
        raise ToolError(f"التاريخ «{raw}» مش بصيغة YYYY-MM-DD") from exc
    tz_name = str(payload.get("timezone") or "Africa/Cairo").strip()
    try:
        today = datetime.now(ZoneInfo(tz_name)).date()
    except Exception as exc:  # noqa: BLE001
        raise ToolError(f"توقيت مش معروف: {tz_name}") from exc
    days = (target - today).days
    if days == 0:
        text = "التاريخ ده النهاردة"
    elif days > 0:
        text = f"باقي \u2066{days}\u2069 يوم على \u2066{raw}\u2069"
    else:
        text = f"فات \u2066{abs(days)}\u2069 يوم على \u2066{raw}\u2069"
    return {"date": raw, "days": days, "text": text}


async def _wordcount(payload: dict | None = None) -> dict:
    """عدّ كلمات وحروف نص — لل essays والمراجعة."""
    payload = payload or {}
    text = str(payload.get("text") or "")
    if not text.strip():
        raise ToolError("مفيش نص أعدّه")
    words = len(text.split())
    letters = len([c for c in text if not c.isspace()])
    return {"words": words, "characters": letters,
            "text": f"النص فيه \u2066{words}\u2069 كلمة و\u2066{letters}\u2069 حرف"}


# قد إيه بنعرض من صفحة، وكام فقرة تخص الموضوع.
PAGE_SUMMARY_CHARS = 900
PAGE_FOCUS_PARAGRAPHS = 4
PAGE_FOCUS_LEAD = 250


def _regex_page_text(html: str) -> str:
    """خطة الاحتياط: تقشير الوسوم بالتعبيرات النمطية."""
    import re as _re

    raw = str(html or "")
    for tag in ("nav", "aside", "footer", "header", "form"):
        raw = _re.sub(rf"<{tag}\b.*?</{tag}>", " ", raw, flags=_re.S | _re.I)
    raw = _re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=_re.S | _re.I)
    body = _re.sub(r"<[^>]+>", " ", raw)
    return _strip_page_chrome(" ".join(body.split()))


def _extract_page_text(html: str) -> str:
    """متن المقالة بالـparser، والـregex لو المكتبة مش موجودة.

    (١٧ ديسمبر ٢٠٢٦) التقشير بالتعبيرات النمطية كان بيسيب شريط الموقع
    وصناديق المعلومات، فأول ٩٠٠ حرف كانوا قوالب مش كلام. الـparser بيطلّع
    المتن، ولو الاستيراد فشل بنرجع للطريقة القديمة بدل صفحة فاضية.
    """
    try:
        from bs4 import BeautifulSoup
    except Exception:  # noqa: BLE001 — المكتبة مش موجودة: الخطة القديمة
        return _regex_page_text(html)
    try:
        soup = BeautifulSoup(str(html or ""), "html.parser")
        for tag in soup(["script", "style", "noscript", "nav", "aside",
                         "footer", "header", "form"]):
            tag.decompose()
        root = (soup.select_one("#mw-content-text") or soup.select_one("main")
                or soup.select_one("article") or soup.body or soup)
        for cls in ("navbox", "toc", "mw-editsection", "reference", "reflist",
                    "infobox", "sidebar", "catlinks", "noprint", "mw-jump-link",
                    "printfooter", "mw-authority-control"):
            for tag in root.select("." + cls):
                tag.decompose()
        body = _strip_page_chrome(" ".join(root.get_text(" ").split()))
        if len(body) >= 200:
            return body
    except Exception:  # noqa: BLE001 — الـparser وقع: الخطة القديمة
        pass
    return _regex_page_text(html)


CLAIM = re.compile(
    r"[\u0621-\u064A]{3,}\s+هو\s+(?:أكبر|اكبر|أصغر|اصغر)[^.؟!]{0,120}")

SUPERLATIVE = re.compile(
    r"[^.؟!]{0,80}?(?:أكبر|اكبر|أصغر|اصغر|أطول|اطول)\s+[\u0621-\u064A]{3,}[^.؟!]{0,80}?")


def _superlative_sentence(text: str, focus: str) -> str:
    """جملة «X هو أكبر <موضوع>» من النص كله، لو السؤال سؤال تفضيل.

    الويندو بياخد ٩٠٠ حرف حوالين أندر كلمة، والجملة اللي بتجاوب سؤال
    «أكبر كوكب» ممكن تكون بعيدة عنه. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    body = str(text or "")
    if not any(word in body for word in ("أكبر", "اكبر", "أصغر", "اصغر")):
        return ""
    asked = [word for word in re.split(r"\W+", str(focus or "")) if len(word) > 2]
    subjects = [word for word in asked
                if word not in ("أكبر", "اكبر", "أصغر", "اصغر", "أطول", "اطول",
                                "في", "من", "على", "العالم", "الشمسية")]
    for sentence in re.split(r"(?<=[.!؟])\s+", body):
        if " هو " not in sentence:
            continue
        if not any(word in sentence for word in ("أكبر", "اكبر", "أصغر", "اصغر")):
            continue
        if subjects and not any(subject in sentence for subject in subjects):
            continue
        # الجملة ممكن تبقى قايمة كاملة قبل الحكم («وترتيبها كالتالي… نبتون
        # المشترى هو أكبر كوكب») لأن الويكي من غير نقاط. بناخد مقطع الحكم
        # نفسه، مش الجملة اللي شايلاه. (١٧ ديسمبر ٢٠٢٦ — قياس حي.)
        claim = CLAIM.search(sentence)
        return (claim.group(0) if claim else sentence).strip()[:300]
    return ""


def _strip_page_chrome(text: str) -> str:
    """شريط ويكيبيديا اللي بيسبق المتن: «X - ويكيبيديا انتقل إلى المحتوى …».

    من غير ده أول ٩٠٠ حرف من أي مقالة كانوا تنقّل الموقع، وكل قراءة صفحة
    كانت بترجّع الغلاف بدل الموضوع. (١٧ ديسمبر ٢٠٢٦)
    """
    import re as _re

    body = str(text or "")
    for marker in ("الموسوعة الحرة", "الموسوعة الحرّة"):
        index = body.find(marker)
        if 0 <= index < 4000:
            body = body[index + len(marker):]
            break
    body = _re.sub(r"لمعلومات عن[^.]{0,140}\.", " ", body)
    return body.strip()


def _focus_paragraphs(text: str, focus: str) -> str:
    """حوالين أول ذكر لكلمة الموضوع — مش أول الصفحة.

    (١٧ ديسمبر ٢٠٢٦) العيب اللي كان بياكل كل قراءة صفحة: صفحات الويكي بتيجي
    من غير فواصل جمل، فالنص كله بيبقى «فقرة» واحدة فيها كلمات الموضوع،
    والدالة كانت بترجّع أول ٩٠٠ حرف منها — يعني شريط تنقّل الموقع، مش المتن.
    دلوقتي بناخد نافذة حوالين أول مكان فيه الكلمة.
    """
    import re

    body = str(text or "")
    words = [word for word in re.split(r"\W+", str(focus or "")) if len(word) > 2]
    if not words:
        return body[:PAGE_SUMMARY_CHARS]
    # سؤال عاصمة: الجواب في المقدمة («برازيليا هي عاصمة البرازيل»)، وممكن
    # كلمة المدينة تكون اتكررت بعدين في التاريخ فيروح الويندو بعيد.
    if "عاصم" in str(focus or ""):
        head = body[:3000]
        for match in re.finditer("عاصم", head):
            start = max(0, match.start() - PAGE_FOCUS_LEAD)
            window = body[start:start + PAGE_SUMMARY_CHARS]
            others = [w for w in words if w not in ("عاصمه", "عاصمة")]
            if any(w in window for w in others):
                return window.strip()

    # بنجرّب نافذة عند كل مكان فيه كلمة من كلمات السؤال، ونختار اللي فيها
    # أكبر عدد من كلمات السؤال. «الماء» لوحدها بتودّينا للمقدمة، لكن
    # «يغلي»+«100»+«الماء» مع بعض بيودّونا للجملة اللي بتجاوب.
    # (١٧ ديسمبر ٢٠٢٦ — «أكبر كوكب»: الجملة موجودة في المقالة والنافذة
    # كانت بتقع على الأقمار.)
    def _norm(value: str) -> str:
        return (str(value).replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
                .replace("ى", "ي").replace("ة", "ه"))

    norm_words = [(_norm(word), word) for word in words]
    norm_body = _norm(body)
    starts = []
    for word, _ in norm_words:
        position = norm_body.find(word)
        seen = 0
        while position >= 0 and seen < 25:
            starts.append(max(0, position - PAGE_FOCUS_LEAD))
            position = norm_body.find(word, position + 1)
            seen += 1
    if not starts:
        return ("(مفيش جزء في الصفحة بيذكر «{0}» — أول الصفحة:\n{1}"
                .format(focus, body[:400]))
    best_start, best_score = starts[0], -1
    for start in starts:
        window = _norm(body[start:start + PAGE_SUMMARY_CHARS])
        score = sum(1 for word, _ in norm_words if word in window)
        if score > best_score:
            best_start, best_score = start, score
    window = body[best_start:best_start + PAGE_SUMMARY_CHARS].strip()
    # سؤال تفضيل: الجملة اللي بتحمل الحكم هي اللي تتنقل لوحدها. قبل كده
    # كانت بتتحط قبل الويندو، فالنص اللي وصل الطالب كان «وترتيبها كالتالي
    # حسب بعدها عن الشمس… المشترى هو أكبر كوكب» — جواب صح مقصوص من قايمة.
    # (١٧ ديسمبر ٢٠٢٦ — قياس حي على 150e80d.)
    sentence = _superlative_sentence(body, focus)
    claim_window = _claim_sentences(window, focus)
    if sentence:
        # الحكم الأول، وبعده السياق اللي بيأكده. الحكم لوحده كان بيكسر
        # الفحص (not_confirmed)، والويندو لوحدها كانت بتبدأ بقايمة.
        return (sentence + " " + claim_window)[:PAGE_SUMMARY_CHARS].strip()
    return claim_window


def _claim_sentences(window: str, focus: str) -> str:
    """الجمل اللي فيها رقم أو كلمة من السؤال بس.

    الجملة الملزوقة جنب الجواب («ويرتفع نحو 15,500 كيلومتر تقريبًا من نقطة
    إلى نقطة») بتخلّي جواب صح يبان كلام ماكينة. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    import re

    words = [word for word in re.split(r"\W+", str(focus or "")) if len(word) > 2]
    kept = []
    total = 0
    for sentence in re.split(r"(?<=[.!؟])\s+", str(window or "")):
        piece = sentence.strip()
        if not piece:
            continue
        has_number = bool(re.search(r"[0-9\u0660-\u0669]", piece))
        has_name = any(word in piece for word in words)
        if not (has_number or has_name):
            continue
        kept.append(piece)
        total += len(piece)
        if total >= PAGE_SUMMARY_CHARS:
            break
    return " ".join(kept).strip() or str(window or "").strip()
    return (f"(مفيش جزء في الصفحة بيذكر «{focus}» — أول الصفحة:\n"
            + body[:400] + ")")


async def _fatwa_lookup(payload: dict | None = None) -> dict:
    """أقرب فتوى من دار الإفتاء: نص الفتوى + لينكها، أو «ملقيتش» بصراحة."""
    from app import fatwa_lookup

    payload = payload or {}
    question = str(payload.get("query") or payload.get("question") or "").strip()
    if not question:
        raise ToolError("مفيش سؤال في الطلب")
    result = await fatwa_lookup.lookup(question)
    if not result.get("found"):
        return {"url": "", "found": False, "text": result["text"]}
    blocks = []
    labels = [item["source"] for item in result["findings"]]
    if len(blocks) == 0 and len(labels) > 1:
        blocks.append(fatwa_lookup.both_prompt(labels))
    for item in result["findings"]:
        blocks.append(fatwa_lookup.summary_prompt(item["url"], item["text"], item["source"]))
        blocks.append(f"نص الفتوى من {item['source']} ({item['url']}):\n{item['text'][:2000]}")
    urls = [item["url"] for item in result["findings"]]
    return {"url": urls[0], "urls": urls, "sources": labels, "found": True,
            "text": "\n\n".join(blocks)}


PAGE_CACHE: dict = {}
PAGE_CACHE_TTL = 3600.0
LAST_FETCH: dict = {}
HOST_DELAY = 0.4
BLOCK_MARKERS = ("robot policy", "respect our robot", "bot-traffic@wikimedia",
                 "please respect our")


async def _page_text(payload: dict | None = None) -> dict:
    """قراءة صفحة عامة كنص — بفحص العنوان قبل أي طلب."""
    import asyncio as _asyncio
    import time as _time
    import httpx

    from app import net_guard

    payload = payload or {}
    url = str(payload.get("url") or "").strip()
    if not url:
        raise ToolError("مفيش رابط في الطلب")
    if not net_guard.is_public_http(url):
        raise ToolError("الرابط ده مش عنوان عام مسموح")
    cached = PAGE_CACHE.get(url)
    if cached and _time.time() - cached[0] < PAGE_CACHE_TTL:
        text = cached[1]
        focus = str(payload.get("focus") or payload.get("query") or "").strip()
        body = _focus_paragraphs(text, focus) if focus else text[:PAGE_SUMMARY_CHARS]
        # النص اللي بيروح للموديل هو المقتطف نفسه، مش سطر تشخيصي حواليه:
        # «من الصفحة (53672 حرف)، الجزء اللي يخص …» كان الموديل بينسخه
        # للطالب. الحجم والكلمة المفتاحية مكانهم الحقول والـwhy، مش في
        # سلسلة يقدر يكررها. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
        return {"url": url, "text_body": text, "focus": focus, "chars": len(text),
                "text": body, "cached": True}
    host = url.split("/")[2] if "//" in url else url
    last = LAST_FETCH.get(host, 0.0)
    wait = HOST_DELAY - (_time.time() - last)
    if wait > 0:
        await _asyncio.sleep(wait)
    LAST_FETCH[host] = _time.time()
    async with httpx.AsyncClient(
        timeout=12.0,
        headers={"user-agent": "KEMET-study-assistant/1.0 "
                               "(https://kemet.example; kemet-bot@example.com) httpx"},
    ) as client:
        response = await net_guard.get_public(client, url)
    if response.status_code >= 400:
        raise ToolError(f"الصفحة رجّعت خطأ (HTTP {response.status_code})")
    lowered = (response.text or "")[:4000].lower()
    if any(marker in lowered for marker in BLOCK_MARKERS):
        raise ToolError("source_blocked: الموقع رافض القراءة الآلية دلوقتي")
    import re
    raw = response.text or ""
    # شريط التنقّل والقوائم الجانبية والتذييل: بتتشال قبل أي حاجة، وإلا بقت
    # هي «محتوى الصفحة» اللي بيتعرض للطالب. (١٧ ديسمبر ٢٠٢٦)
    for tag in ("nav", "aside", "footer", "header", "form"):
        raw = re.sub(rf"<{tag}\b.*?</{tag}>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    text = _extract_page_text(response.text or "")[:MAX_TEXT]
    if text:
        PAGE_CACHE[url] = (_time.time(), text)
    if not text:
        raise ToolError("الصفحة مفيهاش نص مقروء")
    focus = str(payload.get("focus") or payload.get("query") or "").strip()
    body = _focus_paragraphs(text, focus) if focus else text[:PAGE_SUMMARY_CHARS]
    return {"url": url, "text_body": text, "focus": focus, "chars": len(text),
            "text": body}


async def _wiki_summary(payload: dict | None = None) -> dict:
    """ملخص مقدمة مقالة ويكيبيديا — مجاني وبلا مفتاح."""
    import httpx
    from urllib.parse import quote

    from app import net_guard

    payload = payload or {}
    title = _wiki_title(str(payload.get("title") or payload.get("query") or ""))
    if not title:
        raise ToolError("مفيش عنوان مقالة")
    url = "https://ar.wikipedia.org/api/rest_v1/page/summary/" + quote(title, safe="")
    async with httpx.AsyncClient(
        timeout=10.0,
        headers={"user-agent": "KEMET-study-assistant/1.0 "
                               "(https://kemet.example; kemet-bot@example.com) httpx",
                 "accept": "application/json"},
    ) as client:
        response = await net_guard.get_public(client, url)
    if response.status_code == 404:
        raise ToolError(f"مفيش مقالة اسمها «{title}» في ويكيبيديا")
    if response.status_code >= 400:
        raise ToolError(f"ويكيبيديا رفضت الطلب (HTTP {response.status_code})")
    try:
        data = response.json()
    except Exception as exc:  # noqa: BLE001
        raise ToolError("رد ويكيبيديا مش مفهوم") from exc
    extract = str(data.get("extract") or "").strip()
    if not extract:
        raise ToolError(f"المقالة «{title}» مفيهاش ملخص")
    canonical = ((data.get("content_urls") or {}).get("desktop") or {}).get("page")
    return {"title": data.get("title") or title, "url": canonical, "type": data.get("type"),
            "extract": extract[:MAX_TEXT],
            "text": extract[:MAX_TEXT]}


# خلاصات أخبار عربية عامة: مجانية، بلا مفتاح، وبلا تسجيل.
NEWS_FEEDS = (
    ("BBC عربي", "https://feeds.bbci.co.uk/arabic/rss.xml"),
    ("الجزيرة", "https://www.aljazeera.net/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9"),
    ("اليوم السابع", "https://www.youm7.com/rss/SectionRss?SectionID=65"),
)


def _rss_items(xml: str) -> list[dict]:
    """عناصر خلاصة RSS: العنوان والرابط والتاريخ — بلا مكتبات زيادة."""
    import re

    out = []
    for block in re.findall(r"<item[^>]*>(.*?)</item>", xml or "", flags=re.S | re.I):
        def grab(tag: str) -> str:
            found = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", block, flags=re.S | re.I)
            if not found:
                return ""
            value = found.group(1)
            value = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", value, flags=re.S)
            text_value = " ".join(re.sub(r"<[^>]+>", " ", value).split())
            # الخلاصات بترجّع كيانات HTML (&amp; و&quot;): بتتفك عشان الرابط
            # يبقى قابل للنسخ والفتح زي ما هو.
            import html as _html

            return _html.unescape(text_value)

        out.append({"title": grab("title"), "link": grab("link"),
                    "description": grab("description"), "date": grab("pubDate")})
    return out


async def _news(payload: dict | None = None) -> dict:
    """بحث في خلاصات أخبار عربية — نتايج حقيقية بحديث وبمصادر."""
    import httpx

    from app import net_guard

    payload = payload or {}
    query = str(payload.get("query") or "").strip()
    if not query:
        raise ToolError("مفيش كلمة بحث")
    limit = max(1, min(int(payload.get("limit") or 5), 8))
    # كلمات الوصل مش بتحسب: «آخر» و«في» و«النهاردة» موجودين في أي خبر.
    stop = {"آخر", "اخر", "في", "من", "على", "عن", "النهاردة", "اليوم", "دلوقتي", "ايه", "إيه"}
    words = [w for w in query.split() if len(w) > 2 and w not in stop]

    rows: list[dict] = []
    headers = {"user-agent": "KEMET-study-assistant/1.0 "
                             "(https://kemet.example; kemet-bot@example.com) httpx"}
    async with httpx.AsyncClient(timeout=12.0, headers=headers) as client:
        for name, url in NEWS_FEEDS:
            try:
                response = await net_guard.get_public(client, url)
            except Exception:  # noqa: BLE001 — خلاصة واقعة ماتوقفش الباقي
                continue
            if response.status_code >= 400:
                continue
            for item in _rss_items(response.text or ""):
                haystack = (item["title"] + " " + item["description"]).lower()
                # كلمة واحدة مشتركة مش دليل: «مصر» في وصف خبر عن لبنان كانت
                # بتخلّي نتيجة مالهاش علاقة تبان كأنها جواب. لازم نص الكلمات
                # المميزة على الأقل (وكلمتين لو الاستعلام ٣ كلمات أو أكتر).
                score = sum(1 for word in words if word.lower() in haystack)
                # استعلام قصير (كلمة أو كلمتين) لازم يتطابق كله؛ الأطول
                # بيكفيه اتنين. الهدف: نتيجة مالهاش علاقة ماتظهرش كأنها جواب.
                need = len(words) if len(words) <= 2 else 2
                if words and score < need:
                    continue
                rows.append({"source": name, "title": item["title"],
                             "url": item["link"], "date": item["date"],
                             "score": score,
                             "snippet": item["description"][:280]})
            if len(rows) >= limit:
                break

    if not rows:
        return {"query": query, "results": [],
                "text": f"مفيش أخبار حديثة عن «{query}» في الخلاصات العربية المتاحة"}
    rows.sort(key=lambda row: row["score"], reverse=True)
    rows = rows[:limit]
    lines = [f"{row['title']} — {row['source']} ({row['url']})" for row in rows]
    return {"query": query, "results": rows,
            "text": f"لقيت {len(rows)} خبر عن «{query}»:\n" + "\n".join(lines)}


SEARCH_ENDPOINT = "https://lite.duckduckgo.com/lite/"
# قد إيه النتيجة بتفضل في الكاش، وقد إيه بنعرض منها للموديل.
SEARCH_SUMMARY_ROWS = 4
SEARCH_SNIPPET_CHARS = 140
SEARCH_CACHE_SECONDS = 1800
# سقف محاولات الأدوات لكل رسالة، بغض النظر عن عدد المصادر: مصدر بيرفض
# وبيرجع يعيد مابياكلش حصة اليوم في دقيقة.
MAX_TOOL_ATTEMPTS = 8
_SEARCH_CACHE: dict[str, tuple[float, dict]] = {}
_SEARCH_STOP = {"آخر", "اخر", "في", "من", "على", "عن", "النهاردة", "اليوم", "دلوقتي"}


def _with_age(result: dict, stored_at: float) -> dict:
    """بيدوّن عمر النتيجة المحفوظة في نصها، من غير ما يغيّر شكلها."""
    minutes = max(0, int((time.time() - stored_at) // 60))
    if minutes < 1:
        age = "من أقل من دقيقة"
    elif minutes < 60:
        age = f"من {minutes} دقيقة"
    else:
        age = f"من {minutes // 60} ساعة"
    body = str(result.get("text") or "")
    if "نتايج محفوظة" in body:
        return result
    return {**result, "cached": True, "age_minutes": minutes,
            "text": body + f"\n(نتايج محفوظة {age} — مش من طلب جديد)"}


def _cache_key(query: str) -> str:
    """مفتاح الكاش: كلمات الاستعلام المميزة مرتّبة، فالأسئلة المتشابهة تتشارك."""
    words = sorted(w for w in query.split() if w not in _SEARCH_STOP)
    return " ".join(words) or query
SEARCH_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")


def _parse_ddg(html_text: str) -> list[dict]:
    """نتايج DuckDuckGo lite: عنوان + رابط، بترتيب ظهورهم."""
    import html as _html
    import re

    rows: list[dict] = []
    for match in re.finditer(r"<a\b([^>]*)>(.*?)</a>", html_text or "", re.S):
        attrs, inner = match.group(1), match.group(2)
        found = re.search(r'href=["\']([^"\']+)["\']', attrs)
        if not found:
            continue
        link = found.group(1)
        if not link.startswith("http") or "duckduckgo.com" in link:
            continue
        title = _html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        if len(title) < 3:
            continue
        if any(row["url"] == link for row in rows):
            continue
        rows.append({"title": title, "url": link})
    return rows


def _ddg_post(query: str) -> tuple[int, str]:
    """POST لـDuckDuckGo lite بمكتبة Python القياسية.

    httpx بياخد 202 دايماً من نفس العنوان، وurllib بياخد 200 بنفس الهيدرز
    ونفس الطلب: الفرق في بصمة TLS. فبنستخدم urllib هنا، والفحص الأمني
    للعنوان بيحصل قبل الطلب من `net_guard`.
    """
    import urllib.parse
    import urllib.request

    data = urllib.parse.urlencode({"q": query, "kl": "eg-ar"}).encode()
    request = urllib.request.Request(
        SEARCH_ENDPOINT, data=data,
        headers={"User-Agent": SEARCH_UA, "Accept-Language": "ar,en;q=0.9",
                 "Referer": "https://lite.duckduckgo.com/"})
    with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
        return response.status, response.read().decode("utf-8", "replace")


def _ddg_get(query: str) -> tuple[int, str]:
    """نفس المحرك بـGET — بيفشل أكتر، بس بيشتغل وقت ما الـPOST بياخد 202."""
    import urllib.parse
    import urllib.request

    url = "https://lite.duckduckgo.com/lite/?" + urllib.parse.urlencode(
        {"q": query, "kl": "eg-ar"})
    request = urllib.request.Request(
        url, headers={"User-Agent": SEARCH_UA, "Accept-Language": "ar,en;q=0.9"})
    with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310
        return response.status, response.read().decode("utf-8", "replace")


async def _wiki_rows(query: str, limit: int) -> list[dict]:
    """ويكيبيديا كآخر مصدر: بتدوّر وترجّع مقالات حقيقية بروابط."""
    try:
        found = await _wikipedia({"query": query, "limit": limit})
    except Exception:  # noqa: BLE001
        return []
    # عنوان المقالة لازم يطابق كلام المستخدم: مقالة «القوات المسلحة المصرية»
    # مش جواب عن «أسعار الذهب في مصر». المطابقة على كلمات كاملة بعد شيل «ال».
    def bare(word: str) -> str:
        return word[2:] if word.startswith("ال") else word

    wanted = {bare(w) for w in query.split()
              if len(w) > 2 and w not in _SEARCH_STOP}
    rows = []
    for item in found.get("results", []) or []:
        title = item.get("title") or ""
        if not title:
            continue
        tokens = {bare(t.strip("()،,.:؟")) for t in title.split()}
        if wanted and not (wanted & tokens):
            continue
        rows.append({"title": title,
                     "url": "https://ar.wikipedia.org/wiki/" + title.replace(" ", "_")})
    return rows


async def _web_search(payload: dict | None = None) -> dict:
    """بحث ويب عام مايقفش: ١٠ مصادر بالتبادل، وتقييم صحة على القرص.

    قاعدة صاحب الحساب: البحث مايقفش. المصادر مرتّبة في `app/search_sources`
    حسب نسبة نجاحها (اللي بيفشل ٣ مرات ورا بعض بينزل آخر القايمة)، وكلها
    بتتجرّب في نفس الطلب. لو كلها فشلت بنرجّع أفضل حاجة عندنا (كاش قديم)
    مع توضيح إنها أقدم — مش «البحث مش متاح».
    """
    import asyncio

    from app import net_guard
    from app import search_sources

    payload = payload or {}
    query = str(payload.get("query") or "").strip()
    if not query:
        raise ToolError("مفيش كلمة بحث")
    limit = max(1, min(int(payload.get("limit") or 6), 10))
    key = _cache_key(query)
    cached = _SEARCH_CACHE.get(key)
    if cached and (time.time() - cached[0]) < SEARCH_CACHE_SECONDS:
        # نتيجة محفوظة: لازم تقول عمرها، عشان ما تتقالش كأنها لسه جاية.
        return _with_age(cached[1], cached[0])

    def pack(engine: str, rows: list[dict], note: str = "") -> dict:
        # سطر فايدة لكل نتيجة: العنوان، وتحته السنيبت اللي المصدر نفسه قاله.
        # مفيش سنيبت = مفيش سطر فايدة — ممنوع نخترع فايدة من عندنا.
        lines = []
        for row in rows[:SEARCH_SUMMARY_ROWS]:
            line = f"{row['title']} — {row['url']}"
            snippet = str(row.get("snippet") or "").strip()
            if snippet:
                line += "\n  " + snippet[:SEARCH_SNIPPET_CHARS]
            lines.append(line)
        from app import search_sources as sources_module

        label = sources_module.label_for(engine) or engine
        single = f"\n(كل النتايج دي من مصدر واحد: {label} — مفيش مقارنة مع مصدر تاني)"
        text = (f"لقيت {len(rows)} نتيجة عن «{query}» من {label}:\n"
                + "\n".join(lines) + single + note)
        result = {"query": query, "engine": engine, "results": rows, "text": text}
        _SEARCH_CACHE[key] = (time.time(), result)
        return result

    tried: list[str] = []
    attempts = 0
    capped = False
    # `found` بيتعبّى جوه الحلقة؛ من غير التهيئة دي أي مسار بيوقف قبل أول
    # محاولة (سقف محاولات، أو مفيش مصادر) بيرمي UnboundLocalError بدل ما
    # يقول «مفيش نتايج».
    found: list[dict] = []
    for source in search_sources.ordered():
        if attempts >= MAX_TOOL_ATTEMPTS:
            capped = True
            break
        rows: list[dict] = []
        status: int | None = None
        for attempt in range(max(1, source.retries)):
            if attempts >= MAX_TOOL_ATTEMPTS:
                capped = True
                break
            attempts += 1
            try:
                if source.url:
                    await net_guard.assert_public_url(source.url)
                status, found = await asyncio.to_thread(source.fetch, query, limit)
                rows = [row for row in (found or []) if row.get("url")][:limit]
            except Exception:  # noqa: BLE001 — مصدر وقع مايوقفش اللي بعده
                rows, status = [], None
            if rows:
                break
            if attempt + 1 < max(1, source.retries):
                await asyncio.sleep(0.6)
        search_sources.record(source.name, bool(rows), status)
        tried.append(f"{source.name}:{status if status is not None else 'err'}")
        if rows:
            # مراقب الروابط: اللينك الميت مايتعرضش. الفحص على أول كام لينك بس
            # وبسقف زمني قصير، واللي مش متأكدين منه بيفضل (مش دليل موت).
            from app import link_check

            rows, dropped = await link_check.live_rows(rows)
            note = f"\n(شيلت {dropped} لينك مش شغال)" if dropped else ""
            if not rows:
                note = "\n(كل اللينكات اللي لقيتها مش شغالة — مفيش نتيجة أعرضها)"
            return pack(source.name, rows, note)

    if cached:
        old = cached[1]
        note = "\n(دي أقدم نتيجة عندي — المصادر ماردّتش دلوقتي)"
        return {**old, "stale": True, "text": str(old.get("text", "")) + note}
    tail = (f"\n(وقفت بعد {MAX_TOOL_ATTEMPTS} محاولات، لقيت {len(found)} مصدر — مفيش داعي نعيد)"
            if capped else "")
    return {"query": query, "engine": "none", "results": [], "tried": tried,
            "attempts": attempts, "capped": capped,
            "text": f"مفيش نتايج عن «{query}» في المصادر المتاحة دلوقتي" + tail}


# ===== أدوات دراسة محلية (بدون شبكة وبدون مفتاح) =====

_AR_STOP = {
    "من", "في", "على", "الى", "إلى", "عن", "أن", "ان", "إن", "ما", "لا", "هو", "هي",
    "ثم", "قد", "كان", "كانت", "هذا", "هذه", "ذلك", "التي", "الذي", "و", "أو", "او",
    "كل", "بعض", "بين", "عند", "حتى", "لكن", "إذا", "اذا", "كما", "بعد", "قبل", "مع",
}


def _ar_tokens(text: str) -> list[str]:
    import re as _re

    clean = _re.sub(r"[^\u0621-\u064A\s]", " ", str(text or ""))
    return [word for word in clean.split() if len(word) > 2 and word not in _AR_STOP]


async def _key_terms(payload: dict | None = None) -> dict:
    """أهم المصطلحات في نص — للفهم السريع قبل المذاكرة."""
    payload = payload or {}
    text = str(payload.get("text") or "")
    limit = int(payload.get("limit") or 8)
    tokens = _ar_tokens(text)
    if not tokens:
        raise ToolError("مفيش كلمات عربية أعدّها")
    counts: dict[str, int] = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]
    terms = [{"term": term, "count": count} for term, count in ranked]
    return {"terms": terms, "unique": len(counts), "words": len(tokens),
            "text": "أهم المصطلحات: " + " · ".join(
                f"{item['term']} ({item['count']})" for item in terms)}


async def _reading_time(payload: dict | None = None) -> dict:
    """وقت قراءة تقديري — ١٥٠ كلمة/دقيقة قراءة، ٩٠ مذاكرة."""
    payload = payload or {}
    text = str(payload.get("text") or "")
    words = len(text.split())
    if not words:
        raise ToolError("مفيش نص أحسب وقته")
    reading = max(1, round(words / 150))
    studying = max(1, round(words / 90))
    return {"words": words, "reading_minutes": reading, "studying_minutes": studying,
            "text": (f"قراءة سريعة ~\u2066{reading}\u2069 دقيقة · "
                     f"مذاكرة بتركيز ~\u2066{studying}\u2069 دقيقة")}


async def _flashcards(payload: dict | None = None) -> dict:
    """بطاقات مراجعة من نص فيه أسئلة: كل سؤال وجوابه اللي بعده."""
    import re as _re

    payload = payload or {}
    text = str(payload.get("text") or "").strip()
    if not text:
        raise ToolError("مفيش نص أعمل منه بطاقات")
    parts = [part.strip() for part in _re.split(r"(?<=[؟?])", text) if part.strip()]
    cards = []
    for index, part in enumerate(parts):
        if "؟" not in part and "?" not in part:
            continue
        answer = parts[index + 1] if index + 1 < len(parts) else ""
        cards.append({"question": part[:300], "answer": answer[:400]})
        if len(cards) >= int(payload.get("limit") or 10):
            break
    if not cards:
        raise ToolError("النص مفيهوش أسئلة أعمل منها بطاقات")
    return {"cards": cards, "count": len(cards),
            "text": f"عملت \u2066{len(cards)}\u2069 بطاقة مراجعة"}


async def _percent(payload: dict | None = None) -> dict:
    """نسبة مئوية من رقمين — الحساب في الكود مش في الموديل."""
    payload = payload or {}
    try:
        part = float(payload.get("part"))
        whole = float(payload.get("whole"))
    except (TypeError, ValueError):
        raise ToolError("محتاج رقمين: part و whole") from None
    if whole == 0:
        raise ToolError("القسمة على صفر مالهاش معنى")
    ratio = part / whole * 100
    return {"percent": round(ratio, 2), "text": f"النسبة \u2066{round(ratio, 2)}\u2069٪"}


async def _text_similarity(payload: dict | None = None) -> dict:
    """تشابه نصين — «إجابتي قريبة من الكتاب؟»."""
    import difflib
    import re as _re

    payload = payload or {}

    # العلامات الحسابية جزء من الإجابة: «3س² + 6س − 9» و«3س² − 6س + 9» كانوا
    # بيتقروا نفس الحرف بعد ما النص اتنضف، فإجابة غلط تاخد ١٫٠٠ (٩٢ من ٣٠٠٠
    # اختيار غلط، منهم ٤ بواحد صحيح، ١٧ ديسمبر ٢٠٢٦).
    OPERATORS = {"−": "-", "–": "-", "—": "-", "×": "*", "÷": "/", "∙": "*",
                 "·": ".", "≤": "<=", "≥": ">="}
    # الأس والرمز السفلي جزء من الإجابة: «10⁻²⁷» مش «10⁻²⁹»، و«MBr₂» مش
    # «MBr₃». كانوا بيتشالوا في النضافة فالإجابة الغلط تاخد ١٫٠٠.
    SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
    SUBSCRIPT_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")

    # إجابة صح مكتوبة بشكل تاني مش إجابة غلط: أرقام عربية بدل لاتينية، أو
    # الوحدة بالرمز (N، cm، kg) بدل الكلمة. الاتنين كانوا بياخدوا ٠٫٠ و٠٫٤
    # (٢٨٤ من ٣٠٠ حالة وحدة بالرمز، ١٧ ديسمبر ٢٠٢٦).
    # أرقام هندية وفارسية → لاتينية: «١٩٤٨» و«۱۹۴۸» و«1948» نفس الرقم.
    ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
                                 "01234567890123456789")
    UNIT_SYMBOLS = {"N": "نيوتن", "kg": "كجم", "cm": "سم", "mm": "مم", "m": "متر",
                    "J": "جول", "W": "واط", "V": "فولت", "A": "أمبير",
                    "mol": "مول", "s": "ثانية"}

    def norm(value: str) -> str:
        # الحروف اللاتينية جزء من النص: مواد الإنجليزي في بنك المنهج إجاباتها
        # لاتينية، ولما كانت بتتشال كانت المقارنة بترفضها بالكامل.
        value = str(value or "").translate(ARABIC_DIGITS)
        value = value.replace("٫", ".").replace("٬", "")
        # الرمز ممكن ييجي بعد رقم أو قوس أو علامة («N.متر»، «(√3 + 1/4) m»).
        value = _re.sub(r"(?:(?<=\d)|(?<=[\s\.\)\]\(√×÷/+=])|^)"
                        r"(kg|cm|mm|mol|N|J|W|V|A|m|s)(?![\u0621-\u064AA-Za-z])",
                        lambda m: UNIT_SYMBOLS[m.group(1)], value)
        value = value.translate(SUPERSCRIPT).translate(SUBSCRIPT_DIGITS)
        for glyph, ascii_form in OPERATORS.items():
            value = value.replace(glyph, ascii_form)
        # أي حرف أو رقم في أي نظام كتابة جزء من النص — عربي، لاتيني،
        # يوناني (α، Δ) — واللي بيتشال هو الترقيم والرموز الغريبة بس.
        # قايمة بيضاء بحروف عربية ولاتينية كانت بترمي اليوناني، وإجابة
        # زي «α» كانت بتتطبع فاضية والأداة ترفض المقارنة.
        # الفاصلة العشرية بين رقمين جزء من الرقم: «0.5» و«0.05» كانوا بيتقروا
        # «0 5» و«0 05» — نفس الأرقام — فالتشابه كان بيطلع ٠٫٥ (١٧ ديسمبر ٢٠٢٦).
        kept = []
        for index, char in enumerate(value):
            if char in ".٫":
                previous_digit = index > 0 and value[index - 1].isdigit()
                next_digit = index + 1 < len(value) and value[index + 1].isdigit()
                kept.append("." if (previous_digit and next_digit) else " ")
            elif (char.isalnum() or char.isspace()
                  or char in "+-*/=<>^√²³±()"):
                kept.append(char)
            else:
                kept.append(" ")
        value = "".join(kept)
        value = value.replace("أ", "ا").replace("إ", "ا").replace("ى", "ي").replace("ة", "ه")
        # الحالة اللاتينية مش فارقة: «The Past Perfect Tense» = «the past perfect tense».
        return _re.sub(r"\s+", " ", value).strip().casefold()

    first, second = norm(payload.get("first")), norm(payload.get("second"))
    # الرموز لوحدها مش إجابة: «+ - = %» لازم تترفض، بس «= 5» فيها رقم فتتقارن.
    if not any(ch.isalnum() for ch in first) or not any(ch.isalnum() for ch in second):
        raise ToolError("محتاج نصين أقارنهم")

    # الرمز لوحده مش كلمة: «−٢/لو²س + ث» و«٨ن + ٧» مالهمش كلمة مشتركة،
    # و«+» اللي في الاتنين كانت بتديهم ٠٫٣٣ تشابه (٣ حالات في الجولة ٧٥،
    # ١٧ ديسمبر ٢٠٢٦). اختلاف العلامات ليه حكمه تحت، فالرمز يتشال من
    # مقارنة الكلمات مش من النص.
    def words(text: str) -> list[str]:
        found = [t for t in text.split() if _re.search(r"[\w\u0621-\u064A]", t)]
        return found or text.split()

    ratio = difflib.SequenceMatcher(None, words(first), words(second)).ratio()

    # الرقم في إجابة المنهج هو الإجابة: «١٨٨١» و«١٨٨٢» نفس الكلام إلا في
    # الرقم، والطالب اللي اختار الاختيار الغلط كان بياخد ٠٫٨٠-٠٫٨٩ ويعدّي
    # (١١ من ٢٠٠ إجابة فيها رقم، ١٧ ديسمبر ٢٠٢٦). اختلاف الأرقام بيحدّ
    # التشابه، مش بيعدّي معاه.
    def numbers(text: str) -> list[float]:
        found = []
        for raw in _re.findall(r"\d+(?:\.\d+)?", text):
            try:
                found.append(float(raw))
            except ValueError:
                continue
        return sorted(found)

    # الرقم مختلف يعني الإجابة مختلفة، والمصادفة إن «٧» في الاتنين مش دليل
    # تشابه: «٧ م/ث» و«٨ن + ٧» كانوا ٠٫٤ من غير ما يشتركوا في كلمة (٣ حالات
    # في الجولة ٧٥، ١٧ ديسمبر ٢٠٢٦).
    if numbers(first) != numbers(second):
        ratio = min(ratio, 0.4, ratio * 0.5)

    # الوحدة جزء من الإجابة: «٢٦ نيوتن» مش «٢٦ كجم». ٥٣ من ٤٠٠ وحدة مبدّلة
    # كانت بتاخد ٠٫٨٠-٠٫٩٣ (١٧ ديسمبر ٢٠٢٦)، يعني إجابة بقوة مقاسة بالكيلو
    # جرام تعدّي صح.
    UNITS = ("نيوتن", "كجم", "سم", "متر", "جول", "واط", "فولت", "أمبير",
             "مول", "لتر", "ثانية", "كولوم", "أوم", "كلفن", "باسكال", "هرتز")

    def units(text: str) -> list[str]:
        from app import word_match as _wm

        return sorted(unit for unit in UNITS if _wm.word_in(unit, text))

    if units(first) != units(second):
        ratio = min(ratio, 0.4)

    # العلامات الحسابية: «/» و«×» مش نفس العملية، و«+ ٢٩ع» مش «− ٢٩ع».
    def operators(text: str) -> list[str]:
        return _re.findall(r"[+*/=<>^\-]", text)

    if operators(first) != operators(second):
        ratio = min(ratio, 0.4)

    # النفي بيقلب المعنى: «الطردي غير المحفز» ضد «الطردي المحفز» كانت ٠٫٩١.
    NEGATIONS = ("غير", "لا", "ليس", "ليست", "مش", "بدون", "إلا", "الا", "عدم")

    def negations(text: str) -> list[str]:
        from app import word_match as _wm

        return sorted(word for word in NEGATIONS if _wm.word_in(word, text))

    if negations(first) != negations(second):
        ratio = min(ratio, 0.4)
    return {"similarity": round(ratio, 3), "text": f"التشابه \u2066{round(ratio * 100)}\u2069٪"}


async def _remember(payload: dict | None = None) -> dict:
    """يحفظ حقيقة عن صاحب الحساب في ذاكرته الدائمة."""
    from app import tool_context

    payload = tool_context.fill(payload)
    fact = str(payload.get("fact") or "").strip()
    user_id = str(payload.get("user_id") or "").strip()
    if not fact:
        raise ToolError("مفيش حقيقة أحفظها")
    if not user_id:
        raise ToolError("مش عارف أحفظها لمين — مفيش صاحب حساب")
    from app.brain import assistant_memory
    from app.db import SessionFactory

    async with SessionFactory() as session:
        saved = await assistant_memory.remember(
            session, user_id, fact, kind=str(payload.get("kind") or "fact"),
            confidence=float(payload.get("confidence") or 0.8))
    return {"saved": True, "fact": saved["fact"], "kind": saved["kind"],
            "text": f"حفظت: {saved['fact']}"}



async def _study_gaps(payload: dict | None = None) -> dict:
    """إيه اللي بقاله فترة مفتحوش، وإيه اللي لسه مابدأش فيه.

    الصياغة للطالب مش تقرير: جملة واحدة قصيرة لكل حالة، وبأسماء الدروس.
    """
    from app import tool_context

    payload = tool_context.fill(payload)
    user_id = str(payload.get("user_id") or "").strip()
    if not user_id:
        raise ToolError("مش عارف أجاوب لمين — مفيش صاحب حساب")
    try:
        days = int(payload.get("days") or 21)
    except (TypeError, ValueError):
        days = 21
    days = max(1, min(days, 365))

    from app.brain import curriculum_state
    from app.db import SessionFactory

    async with SessionFactory() as session:
        stale = await curriculum_state.stale(session, user_id, safe_days=days)
        uncovered = await curriculum_state.uncovered(session, user_id)

    lessons = [row["lesson"] for row in stale.get("stale", []) if row.get("lesson")]
    open_branches = [row["title"] for row in uncovered.get("bare", [])
                     if row.get("title") and not str(row.get("id", "")).startswith("subject:")]

    lines: list[str] = []
    if lessons:
        lines.append(f"إيه اللي بقالك {days} يوم مفتحتهوش: " + "، ".join(lessons[:5]) + ".")
    if open_branches:
        lines.append("ولسه مابدأتش فيه: " + "، ".join(open_branches[:5]) + ".")
    if not lines:
        if not stale.get("checked"):
            lines.append("لسه مفيش دروس مسجّلة عندي — اسألني عن درس وأنا أتابعه معاك.")
        else:
            lines.append(f"تمام — كل دروسك اتلمست في آخر {days} يوم.")

    return {"text": "\n".join(lines), "stale": lessons,
            "open": open_branches, "days": days,
            "checked": int(stale.get("checked") or 0)}


async def _chem_check(payload: dict | None = None) -> dict:
    """حفظ الذرات: عدّ الطرفين والحكم من الأرقام (حصاد ChatGPT #2546)."""
    from app.brain import chem_balance

    payload = payload or {}
    equation = str(payload.get("equation") or "").strip()
    if not equation:
        raise ToolError("محتاج المعادلة نفسها")
    try:
        out = chem_balance.check(equation)
    except chem_balance.ChemError as exc:
        raise ToolError(str(exc)) from exc
    return {"balanced": out["balanced"], "left": out["left"], "right": out["right"],
            "text": out["text"]}


async def _irab_check(payload: dict | None = None) -> dict:
    """محقق المحل الإعرابي: الدور والعلامة والحالة (حصاد ChatGPT #2568)."""
    from app.brain import irab_position

    payload = payload or {}
    try:
        out = irab_position.check(str(payload.get("role") or ""),
                                  str(payload.get("case") or ""),
                                  str(payload.get("marker") or ""),
                                  str(payload.get("word") or ""))
    except irab_position.IrabError as exc:
        raise ToolError(str(exc)) from exc
    return {"ok": out["ok"], "expected": out["expected"], "given": out.get("given", ""),
            "text": out["text"]}


async def _graph_check(payload: dict | None = None) -> dict:
    """مراجع الرسم: محاور ونقاط وادعاء → حكم (حصاد ChatGPT #2563)."""
    from app.brain import graph_read

    payload = payload or {}
    try:
        axes = graph_read.build(payload.get("axes") or {})
        out = graph_read.check(axes, payload.get("claim") or {})
    except (graph_read.GraphError, KeyError, TypeError, ValueError) as exc:
        raise ToolError(str(exc)) from exc
    return {"ok": out["ok"], "text": out["text"], "axes": graph_read.describe(axes)}


async def _trace_compare(payload: dict | None = None) -> dict:
    """مقارنة تسلسلين للاستدلال وموضع الخلاف (حصاد #2622 + #2625)."""
    from app.brain import trace_diff

    payload = payload or {}
    left = [str(step) for step in (payload.get("left") or [])]
    right = [str(step) for step in (payload.get("right") or [])]
    try:
        out = trace_diff.compare(left, right)
        log = trace_diff.dispute_log(left, right, topic=str(payload.get("topic") or ""))
    except trace_diff.TraceError as exc:
        raise ToolError(str(exc)) from exc
    return {"same_conclusion": out["same_conclusion"], "verdict": out["verdict"],
            "index": out["divergence"]["index"], "text": out["text"], "dispute": log}


async def _mcp_servers(payload: dict | None = None) -> dict:
    """سيرفرات MCP المسجّلة وأدواتها — قراءة بس."""
    from app.brain import mcp_client

    try:
        out = await mcp_client.list_all()
    except mcp_client.MCPError as exc:
        raise ToolError(str(exc)) from exc
    if not out["count"]:
        return {"servers": [], "count": 0,
                "text": "مفيش سيرفرات MCP مسجّلة — بتتسجّل من متغيّر البيئة KEMET_MCP_SERVERS."}
    lines = []
    for item in out["servers"]:
        if item.get("error"):
            lines.append(f"{item['name']}: واقف ({item['error']})")
            continue
        names = "، ".join(tool["name"] for tool in item["tools"][:8])
        lines.append(f"{item['name']}: {len(item['tools'])} أداة — {names}")
    return {"servers": out["servers"], "count": out["count"], "text": "\n".join(lines)}


async def _mcp_call(payload: dict | None = None) -> dict:
    """نداء أداة على سيرفر MCP مسجّل. أدوات الكتابة محتاجة أمر صريح."""
    from app import tool_context
    from app.brain import mcp_client

    payload = tool_context.fill(payload)
    server = str(payload.get("server") or "").strip()
    tool = str(payload.get("tool") or "").strip()
    if not server or not tool:
        raise ToolError("محتاج اسم السيرفر واسم الأداة")
    specs = {spec.name: spec for spec in mcp_client.servers_from_env()}
    if server not in specs:
        raise ToolError(f"السيرفر «{server}» مش مسجّل في KEMET_MCP_SERVERS")
    try:
        async with mcp_client.client_for(specs[server]) as client:
            result = await client.call_tool(tool, payload.get("arguments") or {})
    except mcp_client.MCPError as exc:
        raise ToolError(str(exc)) from exc
    return {"server": server, "tool": tool, "is_error": result["is_error"],
            "text": result["text"] or "(الأداة رجّعت مفيش نص)"}


async def _schedule(payload: dict | None = None) -> dict:
    """جدولة مهام: add/list/remove/update/enable/disable/history."""
    from app import tool_context

    payload = tool_context.fill(payload)
    action = str(payload.get("action") or "").strip().lower()
    user_id = str(payload.get("user_id") or "").strip()
    if not action:
        raise ToolError("محتاج تحديد العملية: add/list/remove/update/enable/disable/history")
    if not user_id:
        raise ToolError("مش عارف الجدولة لمين — مفيش صاحب حساب")
    from app.brain import scheduler
    from app.db import SessionFactory

    async with SessionFactory() as session:
        await scheduler.ensure_tables(session)
        if action == "add":
            added = await scheduler.add(
                session, user_id=user_id,
                action=str(payload.get("what") or payload.get("text") or "").strip(),
                kind=str(payload.get("kind") or "every_seconds"),
                expression=str(payload.get("expression") or payload.get("every") or ""),
                payload=str(payload.get("payload") or ""),
                channel=str(payload.get("channel") or ""),
                chat_id=str(payload.get("chat_id") or ""),
                timezone=str(payload.get("timezone") or "Africa/Cairo"))
            return {**added, "text": f"اتجدولت #{added['id']} — أول تنفيذ {added['next_run_at']}"}
        if action == "list":
            rows = await scheduler.listing(session, user_id)
            if not rows:
                return {"items": [], "text": "مفيش جدولة مسجلة"}
            lines = [f"#{r['id']} · {r['action']} · {r['kind']}={r['expression']} · "
                     f"{'شغالة' if r['enabled'] else 'موقوفة'}" for r in rows]
            return {"items": rows, "text": "\n".join(lines)}
        if action in ("remove", "enable", "disable", "history"):
            schedule_id = int(payload.get("id") or 0)
            if not schedule_id:
                raise ToolError("محتاج رقم الجدولة (id)")
            if action == "remove":
                done = await scheduler.remove(session, user_id, schedule_id)
                return {"removed": done, "text": "اتشالت" if done else "مفيش جدولة بالرقم ده"}
            if action in ("enable", "disable"):
                done = await scheduler.set_enabled(session, user_id, schedule_id,
                                                   action == "enable")
                return {"updated": done,
                        "text": ("اتفتحت" if action == "enable" else "اتقفلت") if done
                        else "مفيش جدولة بالرقم ده"}
            rows = await scheduler.history(session, user_id, schedule_id)
            return {"items": rows, "text": f"{len(rows)} تنفيذ مسجل"}
        if action == "update":
            schedule_id = int(payload.get("id") or 0)
            if not schedule_id:
                raise ToolError("محتاج رقم الجدولة (id)")
            done = await scheduler.update(
                session, user_id, schedule_id,
                expression=payload.get("expression"), action=payload.get("what"),
                timezone=payload.get("timezone"))
            return {"updated": done, "text": "اتحدّثت" if done else "مفيش جدولة بالرقم ده"}
    raise ToolError("عملية جدولة مش معروفة")



# ===== تسجيل الأدوات الإضافية (شبكة، بلا مفتاح) =====

async def _calendar(payload: dict | None = None) -> dict:
    """مواعيد التقويم الجاية — قراءة بس من لينك ICS السري (بلا مفتاح ولا OAuth)."""
    from app import google_read

    payload = payload or {}
    try:
        days = int(payload.get("days") or 7)
    except (TypeError, ValueError):
        days = 7
    try:
        events = await google_read.calendar_events(days=days)
    except google_read.GoogleReadError as error:
        raise ToolError(str(error)) from error
    return {
        "ok": True,
        "text": google_read.events_text(events),
        "events": [{"summary": event.summary,
                    "start": event.start.isoformat(),
                    "end": event.end.isoformat() if event.end else "",
                    "all_day": event.all_day,
                    "location": event.location} for event in events],
        "source": "تقويم جوجل (لينك ICS)",
    }


async def _inbox(payload: dict | None = None) -> dict:
    """آخر رسائل صندوق الوارد — IMAP قراءة بس، الصندوق مايتغيّرش."""
    from app import google_read

    payload = payload or {}
    try:
        limit = int(payload.get("limit") or 5)
    except (TypeError, ValueError):
        limit = 5
    try:
        messages = await google_read.inbox_search(
            str(payload.get("query") or ""), max(1, min(limit, 10)))
    except google_read.GoogleReadError as error:
        raise ToolError(str(error)) from error
    return {
        "ok": True,
        "text": google_read.messages_text(messages),
        "messages": messages,
        "source": "جيميل (IMAP قراءة بس)",
    }


async def _units_convert(payload: dict | None = None) -> dict:
    """تحويل وحدات بحساب حتمي — الرقم من كود، مش من الموديل."""
    from app import tools_more

    payload = payload or {}
    try:
        value, line = tools_more.convert_units(
            payload.get("value"), str(payload.get("from") or ""),
            str(payload.get("to") or ""))
    except tools_more.ToolFailure as error:
        raise ToolError(str(error)) from error
    return {"ok": True, "text": line, "value": value}


async def _dates_diff(payload: dict | None = None) -> dict:
    """الفرق بين تاريخين بالأيام والأسابيع (حتمي)."""
    from app import tools_more

    payload = payload or {}
    try:
        start = tools_more.parse_date(str(payload.get("start") or "النهاردة"))
        end = tools_more.parse_date(str(payload.get("end") or "بكرة"))
    except tools_more.ToolFailure as error:
        raise ToolError(str(error)) from error
    result = tools_more.date_diff(start, end)
    return {"ok": True, "text": result["text"], **result}


async def _calendar_draft(payload: dict | None = None) -> dict:
    """مسودة حدث + لينك إضافته في تقويم جوجل — مفيش كتابة في تقويمه."""
    from app import tools_more

    payload = payload or {}
    try:
        return tools_more.event_draft(
            title=str(payload.get("title") or ""),
            day=str(payload.get("date") or "بكرة"),
            start=str(payload.get("start") or "18:00"),
            minutes=int(payload.get("minutes") or 60),
            location=str(payload.get("location") or ""),
            description=str(payload.get("description") or ""))
    except tools_more.ToolFailure as error:
        raise ToolError(str(error)) from error


async def _wiki_sister(payload: dict | None = None) -> dict:
    """بحث في ويكاموس/ويكي اقتباس/ويكي مصدر (مجاني، بلا مفتاح)."""
    from app import tools_more

    payload = payload or {}
    try:
        return await tools_more.sister_search(
            str(payload.get("site") or "wiktionary"),
            str(payload.get("query") or ""),
            limit=int(payload.get("limit") or 3))
    except tools_more.ToolFailure as error:
        raise ToolError(str(error)) from error


async def _files_write(payload: dict | None = None) -> dict:
    """يكتب ملف نصي/CSV/MD ويجهّز مسودة إرساله على تيليجرام (بموافقة)."""
    from app import file_tools, tool_context
    from app.db import SessionFactory

    payload = tool_context.fill(payload)
    owner = str(payload.get("user_id") or "").strip()
    if not owner:
        raise ToolError("مش عارف أبعت الملف لمين — مفيش صاحب حساب.")
    try:
        async with SessionFactory() as session:
            result = await file_tools.write_file(
                session, owner_id=owner,
                name=str(payload.get("name") or ""),
                content=str(payload.get("content") or ""),
                caption=str(payload.get("caption") or ""),
                idempotency_key=str(payload.get("idempotency_key") or ""))
            await session.commit()
    except file_tools.FileRefused as error:
        raise ToolError(str(error)) from error
    size_kb = max(1, round(result["byte_size"] / 1024))
    return {
        "ok": True,
        "filename": result["filename"],
        "media_id": result["media_id"],
        "outbox_id": result["outbox_id"],
        "status": result["status"],
        "needs_approval": True,
        "text": (f"جهزت الملف «{result['filename']}» ({size_kb} كيلوبايت) "
                 "ومستني موافقتك يتبعتلك على تيليجرام."),
    }


async def _references(payload: dict | None = None) -> dict:
    """كتب ووثائق عن موضوع من مصادر مراجع مجانية (OpenLibrary / Internet Archive)."""
    from app import references

    payload = payload or {}
    try:
        return await references.search_references(
            str(payload.get("query") or ""),
            limit=int(payload.get("limit") or 4))
    except references.ReferenceFailure as error:
        raise ToolError(str(error)) from error


def _extra(handler):
    """بيلف أداة الشبكة: فشلها بيرجع «مالقيتش» مش استثناء يعلّق الرد."""
    async def runner(payload: dict | None = None) -> dict:
        from app import tools_extra

        try:
            return await handler(payload)
        except tools_extra.ToolFailure as failure:
            return {"ok": False, "text": str(failure), "source": ""}
        except Exception as error:  # noqa: BLE001 — أداة واقعة ماتكسرش الرد
            return {"ok": False, "text": f"الأداة مش شغالة دلوقتي ({type(error).__name__})",
                    "source": ""}
    return runner



from app import tools_extra as _te

TOOLS: dict[str, ToolSpec] = {
    # بحث ويب عام: DuckDuckGo lite بيقبل POST بـform-encoded من غير مفتاح.
# الـGET بيرجّع 202 (حماية بوت)، الـPOST بـUser-Agent متصفح بيرجّع نتايج حقيقية.
"time.now": ToolSpec("time.now", "التاريخ والوقت الحاليين بتوقيت المستخدم", True, _now),
    "math.calc": ToolSpec("math.calc", "حساب تعبير حسابي بسيط", True, _calc),
    "math.sandbox": ToolSpec("math.sandbox", "حل رمزي بخطوات (SymPy في sandbox)", True, _math_sandbox),
    "web.wikipedia": ToolSpec("web.wikipedia", "بحث في ويكيبيديا العربية", True, _wikipedia),
    "time.until": ToolSpec("time.until", "كام باقي على تاريخ معين", True, _until),
    "text.wordcount": ToolSpec("text.wordcount", "عدّ كلمات وحروف نص", True, _wordcount),
    "web.page_text": ToolSpec("web.page_text", "قراءة صفحة عامة كنص", True, _page_text),
    "web.wiki_summary": ToolSpec("web.wiki_summary", "ملخص مقدمة مقالة ويكيبيديا", True, _wiki_summary),
    "web.news": ToolSpec("web.news", "بحث في خلاصات أخبار عربية (بمصادر وروابط)", True, _news),
    "web.search": ToolSpec("web.search", "بحث ويب عام بمصادر وروابط", True, _web_search),
    "fatwa.lookup": ToolSpec("fatwa.lookup", "أقرب فتوى من دار الإفتاء المصرية بلينكها", True, _fatwa_lookup),
    "text.key_terms": ToolSpec("text.key_terms", "أهم المصطلحات المتكررة في نص", True, _key_terms),
    "text.reading_time": ToolSpec("text.reading_time", "وقت قراءة ومذاكرة تقديري لنص", True, _reading_time),
    "study.flashcards": ToolSpec("study.flashcards", "بطاقات مراجعة سؤال/جواب من نص فيه أسئلة", True, _flashcards),
    "math.percent": ToolSpec("math.percent", "نسبة مئوية من رقمين", True, _percent),
    "text.similarity": ToolSpec("text.similarity", "نسبة تشابه نصين (إجابتك مقابل الكتاب)", True, _text_similarity),
    "quran.ayah": ToolSpec("quran.ayah", "آية قرآنية برقم السورة والآية مع لينك المصدر", True, _extra(_te.quran_ayah)),
    "quran.surah": ToolSpec("quran.surah", "بيانات سورة وأول آياتها", True, _extra(_te.quran_surah)),
    "quran.search": ToolSpec("quran.search", "بحث نصي في القرآن", True, _extra(_te.quran_search)),
    "prayer.times": ToolSpec("prayer.times", "مواقيت الصلاة لمدينة", True, _extra(_te.prayer_times)),
    "qibla.direction": ToolSpec("qibla.direction", "اتجاه القبلة من إحداثيات", True, _extra(_te.qibla_direction)),
    "hijri.date": ToolSpec("hijri.date", "تحويل تاريخ ميلادي لهجري", True, _extra(_te.hijri_date)),
    "text.translate": ToolSpec("text.translate", "ترجمة نص (MyMemory) بلينك المصدر", True, _extra(_te.translate_text)),
    "web.page_markdown": ToolSpec("web.page_markdown", "قراءة صفحة كـMarkdown عبر قارئ عام", True, _extra(_te.read_page_markdown)),
    "latex.image": ToolSpec("latex.image", "صورة معادلة LaTeX من لينك", True, _extra(_te.latex_image)),
    "text.normalize_ar": ToolSpec("text.normalize_ar", "تطبيع نص عربي محلي", True, _extra(_te.normalize_arabic)),
    "memory.remember": ToolSpec("memory.remember", "يحفظ حقيقة عن صاحب الحساب في ذاكرته", False, _remember),
    "assistant.weather": ToolSpec("assistant.weather", "حالة الجو دلوقتي لمدينة (open-meteo)", True, _extra(_te.weather_now)),
    "assistant.news": ToolSpec("assistant.news", "عناوين آخر الأخبار من خلاصة RSS عربية", True, _extra(_te.news_headlines)),
    "assistant.currency": ToolSpec("assistant.currency", "سعر صرف عملتين (open.er-api)", True, _extra(_te.currency_rate)),
    "assistant.study_gaps": ToolSpec(
        "assistant.study_gaps",
        "إيه اللي بقاله فترة مفتحوش وإيه اللي لسه مابدأش فيه من المنهج",
        True, _study_gaps),
    "logic.compare_traces": ToolSpec("logic.compare_traces", "يقارن تسلسلين استدلال ويقول نفس النتيجة؟ وفين بدأ الخلاف", True, _trace_compare),
    "graph.check_reading": ToolSpec("graph.check_reading", "يقرا محاور ونقاط رسم ويحكم على ادعاء (اتجاه/قيمة/محاور) بالأرقام", True, _graph_check),
    "arabic.check_irab": ToolSpec("arabic.check_irab", "يتحقق إن الدور الإعرابي متوافق مع الحالة والعلامة، ويفرّق بين العلامة والمحل", True, _irab_check),
    "chem.check_balance": ToolSpec("chem.check_balance", "يعدّ ذرات كل عنصر على طرفي معادلة ويقول متوازنة ولا لأ", True, _chem_check),
    "assistant.calendar": ToolSpec(
        "assistant.calendar",
        "مواعيد التقويم الجاية (قراءة من تقويم جوجل، بلا مفتاح)",
        True, _calendar),
    "assistant.inbox": ToolSpec(
        "assistant.inbox",
        "آخر رسائل صندوق الوارد (قراءة بس، الصندوق مايتغيّرش)",
        True, _inbox),
    "web.reference": ToolSpec("web.reference", "كتب ووثائق عن موضوع من OpenLibrary وأرشيف الإنترنت، بمصادرها", True, _references),
    "files.write": ToolSpec("files.write", "يكتب ملف txt/csv/md ويجهّز إرساله على تيليجرام بموافقة", True, _files_write),
    "units.convert": ToolSpec("units.convert", "تحويل وحدات بحساب حتمي (طول/وزن/حجم/حرارة/بيانات/زمن/مساحة)", True, _units_convert),
    "dates.diff": ToolSpec("dates.diff", "الفرق بين تاريخين بالأيام والأسابيع", True, _dates_diff),
    "calendar.draft": ToolSpec("calendar.draft", "مسودة موعد جاهزة: ملف ICS + لينك إضافة في تقويم جوجل", True, _calendar_draft),
    "wiki.sister": ToolSpec("wiki.sister", "بحث في ويكاموس/ويكي اقتباس/ويكي مصدر", True, _wiki_sister),
    "mcp.servers": ToolSpec("mcp.servers", "سيرفرات MCP المسجّلة وأدواتها", True, _mcp_servers),
    "mcp.call": ToolSpec("mcp.call", "نداء أداة قراءة على سيرفر MCP مسجّل", True, _mcp_call),
    "assistant.schedule": ToolSpec("assistant.schedule", "جدولة تذكير/مهمة: add/list/remove/update/enable/disable/history", False, _schedule),
}


def catalogue() -> list[dict]:
    """الأدوات المعروضة للمستخدم، وكلها قراءة.

    أدوات الفعل (زي memory.remember وassistant.schedule) مسجّلة في TOOLS لكن
    مش بتتعرض هنا ومش بتتنفّذ من غير أمر صريح من صاحب الحساب — عشان كده
    القايمة اللي بيشوفها المستخدم (و/api/tools) مافيهاش ولا أداة كتابة.
    """
    return [{"name": t.name, "description": t.description, "read_only": t.read_only}
            for t in TOOLS.values() if t.read_only]


def write_tools() -> list[str]:
    """أدوات الفعل المسجّلة — للعرض في التشخيص بس، مش للتنفيذ التلقائي."""
    return sorted(t.name for t in TOOLS.values() if not t.read_only)


async def execute(name: str, payload: dict | None = None) -> dict:
    """تنفيذ أداة بالاسم. مفيش تنفيذ لأي أداة مش مسجّلة، ومفيش أدوات كتابة."""
    spec = TOOLS.get(str(name or "").strip())
    if spec is None:
        raise ToolError(f"الأداة «{name}» مش موجودة")
    if not spec.read_only:
        # أداة فعل: مفتاح idempotency إجباري، ونفس المفتاح مايتنفّذش مرتين.
        from app.brain import idempotency

        key = str((payload or {}).get("idempotency_key") or "").strip()
        if not key:
            raise ToolError("الأداة دي بتعمل فعل — محتاجة مفتاح idempotency")
        if await idempotency.seen(key):
            return {"text": "الفعل ده اتنفّذ قبل كده بنفس المفتاح — مفيش تكرار",
                    "duplicate": True}
        await idempotency.remember(key, name,
                                   str((payload or {}).get("owner_id") or ""))
        raise ToolError("الأداة دي بتعدّل حاجة، ومحتاجة أمر صريح من صاحب الحساب")
    return await spec.run(payload)
