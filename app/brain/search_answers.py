"""Bounded app-chat answers built from source text, never search headlines alone."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx

from app import net_guard, tool_executor


CAIRO = ZoneInfo("Africa/Cairo")
NEWS_REQUEST = re.compile(
    r"^(?:(?:لخّ?ص(?:\s*لي)?|هات(?:\s*لي)?|جيب(?:\s*لي)?)\s+)?"
    r"(?:[اآأإ]خر\s+|[اأ]حدث\s+)?(?:ال)?[اآأإ]خبار(?:\s+(.*))?$"
)
TOPIC_STOP = {
    "في", "عن", "النهارده", "النهاردة", "اليوم", "دلوقتي", "دلوقت", "اخر", "آخر",
}
TODAY = {"النهارده", "النهاردة", "اليوم"}
PUBLISHERS = {
    "BBC عربي": ("bbc.com", "bbc.co.uk"),
    "الجزيرة": ("aljazeera.net",),
    "اليوم السابع": ("youm7.com",),
}
MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
    "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)
TRIM = " ؟?!،."


@dataclass(frozen=True)
class Answer:
    text: str
    tool: str
    found: bool


def _norm(text: str) -> list[str]:
    body = text.casefold().translate(str.maketrans("أإآىة", "ااايه"))
    return re.findall(r"[^\W_]+", re.sub(r"[\u064b-\u065fـ]", "", body))


def _published(raw: str) -> datetime | None:
    try:
        stamp = parsedate_to_datetime(raw)
        if stamp.tzinfo is not None:
            return stamp.astimezone(CAIRO)
    except (TypeError, ValueError):
        pass
    m = re.fullmatch(r"[^،]+،\s*(\d{1,2})\s+(\S+)\s+(\d{4})\s+(\d{1,2}):(\d\d)\s*([مص])", raw)
    if not m:
        return None
    day, month, year, hour, minute, ampm = m.groups()
    try:
        return datetime(int(year), MONTHS.index(month) + 1, int(day),
                        int(hour) % 12 + (12 if ampm == "م" else 0), int(minute), tzinfo=CAIRO)
    except ValueError:
        return None


def _publisher_url(raw: str, domains: tuple[str, ...]) -> bool:
    if not raw or not re.fullmatch(r"https://[^\s\x00-\x1f<>\"']+", raw):
        return False
    try:
        p = urlsplit(raw)
        host = p.hostname or ""
        return not p.username and not p.password and all(
            (p.port is None or p.port == 443, bool(p.path.strip("/")))
        ) and any(host == d or host.endswith("." + d) for d in domains)
    except ValueError:
        return False


async def _news(topic: str, today: bool) -> Answer:
    now = datetime.now(CAIRO)
    words = set(_norm(topic))

    async def load(client: httpx.AsyncClient, source: str, url: str):
        try:
            response = await asyncio.wait_for(net_guard.get_public(client, url), timeout=4)
        except (httpx.HTTPError, TimeoutError, asyncio.TimeoutError, ValueError, RuntimeError):
            return []
        if response.status_code != 200:
            return []
        rows = []
        for item in tool_executor._rss_items(response.text):
            stamp = _published(item["date"])
            title, link = item["title"], item["link"]
            description = re.split(r"\s+المصدر\s*:", item["description"], maxsplit=1)[0].strip()
            if (not stamp or not now - timedelta(hours=24) <= stamp <= now
                    or (today and stamp.date() != now.date())):
                continue
            if not (title and description and _publisher_url(link, PUBLISHERS.get(source, ()))):
                continue
            if not words.issubset(_norm(title + " " + description)):
                continue
            rows.append((stamp, source, title, description, link))
        return rows

    async with httpx.AsyncClient(timeout=3.5, headers={"user-agent": "KEMET RSS reader/1.0"}) as client:
        batches = await asyncio.gather(*(load(client, *feed) for feed in tool_executor.NEWS_FEEDS))
    found = sorted((item for rows in batches for item in rows), reverse=True)
    sections, seen, links = [], set(), set()
    for stamp, source, title, description, link in found:
        key = " ".join(_norm(title))
        if key in seen or link in links:
            continue
        seen.add(key)
        links.add(link)
        sections.append(f"• {description}\nالمصدر: {source} ({stamp:%d/%m %H:%M} بتوقيت القاهرة)\n{link}")
        if len(sections) == 3:
            break
    if not sections:
        return Answer("ملقيتش أخبار حديثة أقدر أؤكدها من الخلاصات المتاحة.", "web.news", False)
    return Answer("\n\n".join(sections), "web.news", True)


PRICE_MARKERS = {"سعر", "اسعار", "بكام", "بكم", "تكلفه", "ثمن", "price", "cost"}
PRICE_PAGES = {
    "netflix": "https://www.netflix.com/eg/",
    "spotify": "https://www.spotify.com/eg/premium/",
    "youtube": "https://www.youtube.com/premium?gl=EG&hl=ar",
}


async def _price(body: str, detected: tuple[str, dict] | None) -> Answer | None:
    from app import tool_intent, web_search
    from app.brain import sourcing

    words = set(_norm(body))
    if not words & PRICE_MARKERS:
        return None
    # Don't take a descriptive sentence that mentions prices as a lookup.
    prefix = next((hint for hint in sorted(tool_intent.SEARCH_HINTS, key=len, reverse=True)
                   if body.startswith(hint + " ")), "")
    asks = bool(prefix) or (detected is not None and detected[0] == "web.search") or bool(
        re.match(r"^(?:كم|كام|[إا]يه|ما|سعر|[اأ]سعار|بكام|بكم)\b", body)
        or words & {"بكام", "بكم"}
    )
    if not asks:
        return None
    if re.fullmatch(
        r"(?:[اأ]سعار|سعر|تكلفة)\s+(?:ال)?(?:لابتوب|لاب توب|لابتوبات)(?:\s+(?:في مصر|مصر|النهارده|النهاردة|اليوم))*",
        str((detected[1] if detected else {}).get("query") or body[len(prefix):]).strip(TRIM),
    ):
        return Answer("السعر بيختلف حسب الموديل والمواصفات. عندك موديل معين، ولا تحب تديني ميزانية عشان أضيّق البحث؟", "web.price", False)
    matches = [(key, url) for key, url in PRICE_PAGES.items()
               if any(set(_norm(alias)).issubset(words) for alias in web_search.PRODUCT_ALIASES[key])]
    if len(matches) != 1:
        return None
    product, url = matches[0]
    try:
        quotes = await asyncio.wait_for(web_search.read_official_prices(url, visible_only=True), timeout=4.5)
    except (ValueError, TimeoutError, asyncio.TimeoutError, httpx.HTTPError):
        quotes = []
    sources = sourcing.sources_that_answer(body, [
        {"text": line, "url": url, "context": web_search.product_context(product), "origin": "official"}
        for line in quotes if len(line) <= 220 and not any(mark in line for mark in ("{", "}", "base64", "https://"))
    ])
    if sourcing.disagreement(sources):
        return Answer("الصفحة الرسمية بتعرض أرقام مختلفة، ومش قادر أأكد السعر المطلوب منها.", "web.price", False)
    accepted = sourcing.allowed_sources(body, sources)
    best = next((item for item in sourcing.rank(accepted) if item.official and sourcing.primary_price(item.sentence)), None)
    if best is None or not sourcing.answer_allowed(body, accepted, publisher_known=True):
        return Answer(f"ملقيتش سعر أقدر أأكد إنه ينطبق على طلبك في الصفحة الرسمية.\n{url}", "web.price", False)
    when = datetime.now(CAIRO).strftime("%Y-%m-%d %H:%M")
    return Answer(f"{best.sentence}\n\nالمصدر الرسمي: {best.domain}\nاتراجعت الصفحة: {when} بتوقيت القاهرة\n{best.url}", "web.price", True)


async def _in_app(text: str, detected: tuple[str, dict] | None) -> Answer | None:
    body = " ".join(text.split()).strip(TRIM)
    price = await _price(body, detected)
    if price is not None:
        return price
    news = NEWS_REQUEST.fullmatch(body)
    if news:
        rest = (news.group(1) or "").split()
        if len(rest) > 6 or set(rest) & {"أمس", "امبارح", "أول", "الأسبوع", "الاسبوع", "الشهر"}:
            return None
        topic = " ".join(word for word in rest if word not in TOPIC_STOP)
        return await _news(topic, bool(set(rest) & TODAY))
    if not detected or detected[0] not in ("web.search", "web.wiki_summary"):
        return None
    args = detected[1]
    query = str(args.get("query") or args.get("title") or "").strip()
    tokens = _norm(query)
    # A lead about a named topic is useful, but it cannot answer a question
    # about a price, a comparison, or a changing fact with the same name.
    if (not 1 <= len(tokens) <= 5 or not re.fullmatch(r"[^\W_]+(?:\s+[^\W_]+)*", query)
            or set(tokens) & {"سعر", "اسعار", "بكام", "اخبار", "اليوم", "النهارده", "دلوقتي",
                              "افضل", "ارخص", "مقارنه", "كم", "كام", "هل", "مين", "امتي", "ليه", "ازاي"}):
        return None
    try:
        page = await asyncio.wait_for(tool_executor._wiki_summary({"title": query}), timeout=4)
    except (tool_executor.ToolError, httpx.HTTPError, TimeoutError, asyncio.TimeoutError, ValueError, RuntimeError):
        return None
    link = page.get("url") or ""
    if (page.get("type") != "standard" or not _publisher_url(link, ("ar.wikipedia.org",))
            or not set(tokens).issubset(_norm(page["title"]))):
        return None
    content = page["extract"].splitlines()[0].strip()
    if not content:
        return None
    sentences = re.split(r"(?<=[.!؟])\s+", content)
    extract = " ".join(sentences[:2])
    if len(extract) > 700:
        return None
    return Answer(f"{extract}\n\nالمصدر: ويكيبيديا العربية\n{link}", "web.wiki_summary", True)


async def in_app(text: str, detected: tuple[str, dict] | None) -> Answer | None:
    """Technical failures must not stall the chat's normal tool path."""
    try:
        return await asyncio.wait_for(_in_app(text, detected), timeout=6)
    except Exception:
        return None
