"""مصادر البحث: عشرة مصادر مجانية بلا مفتاح، مرتّبة بتقييم صحة على القرص.

قاعدة صاحب الحساب: البحث مايقفش. فكل مصدر هنا بيتجرّب بالترتيب في نفس
الطلب، والمصدر اللي بيفشل ٣ مرات ورا بعض بينزل لآخر الترتيب تلقائيًا،
واللي بينجح بيرجع فوق. الحالة بتتخزن على القرص فبتفضل بين التشغيلات.

كل الطلبات بتمر من `net_guard` الأول: أي عنوان مش عام بيترفض قبل ما يفتح.
"""
from __future__ import annotations

import html as _html
import json
import os
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Awaitable, Callable

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
TIMEOUT = 15

DATA_DIR = os.environ.get("KEMET_DATA_DIR") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
HEALTH_PATH = os.environ.get("KEMET_SEARCH_HEALTH") or os.path.join(
    DATA_DIR, "search_health.json")

BLOCK_STATUSES = (202, 403, 429)
DOWNGRADE_AFTER = 3


# سياسة ويكيميديا بترفض أي user-agent بلا وسيلة تواصل (403)، فالمصادر
# الموسوعية بتستخدم وكيل معرّف باسمه وبعنوان تواصل.
WIKI_UA = ("KEMET-study-assistant/1.0 "
           "(https://kemet.example; kemet-bot@example.com) httpx")


def _fetch(url: str, data: dict[str, str] | None = None,
           agent: str = UA) -> tuple[int, str]:
    """طلب واحد بـurllib (httpx بياخد 202 من محركات البحث: بصمة TLS)."""
    body = urllib.parse.urlencode(data).encode() if data else None
    request = urllib.request.Request(url, data=body, headers={
        "User-Agent": agent, "Accept-Language": "ar,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Referer": urllib.parse.urlsplit(url)._replace(path="/", query="").geturl(),
    })
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
        return response.status, response.read().decode("utf-8", "replace")


def _strip(text: str) -> str:
    return _html.unescape(re.sub(r"<[^>]+>", " ", text or "")).strip()


def _anchors(markup: str, skip: tuple[str, ...], limit: int) -> list[dict]:
    """نتايج عامة من صفحة HTML: روابط خارجية بعنوان مفهوم."""
    rows: list[dict] = []
    for match in re.finditer(r"<a\b([^>]*)>(.*?)</a>", markup or "", re.S):
        found = re.search(r'href=["\']([^"\']+)["\']', match.group(1))
        if not found:
            continue
        link = found.group(1)
        if not link.startswith("http") or any(part in link for part in skip):
            continue
        title = " ".join(_strip(match.group(2)).split())
        if len(title) < 8:
            continue
        if any(row["url"] == link for row in rows):
            continue
        rows.append({"title": title, "url": link})
        if len(rows) >= limit:
            break
    return rows


def _rss(markup: str, skip: tuple[str, ...], limit: int) -> list[dict]:
    rows: list[dict] = []
    for block in re.findall(r"<item[^>]*>(.*?)</item>", markup or "", flags=re.S | re.I):
        def grab(tag: str) -> str:
            found = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", block, flags=re.S | re.I)
            if not found:
                return ""
            value = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", found.group(1), flags=re.S)
            return " ".join(_strip(value).split())

        link = grab("link")
        title = grab("title")
        if link.startswith("http") and title:
            rows.append({"title": title, "url": link})
        if len(rows) >= limit:
            break
    return rows


# ---- المصادر: كل واحد بيرجّع (كود HTTP، نتايج) -----------------------------

def ddg_lite_post(query: str, limit: int) -> tuple[int, list[dict]]:
    status, body = _fetch("https://lite.duckduckgo.com/lite/",
                          {"q": query, "kl": "eg-ar"})
    return status, _anchors(body, ("duckduckgo.com",), limit)


def ddg_html_get(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    status, body = _fetch(url)
    return status, _anchors(body, ("duckduckgo.com",), limit)


def brave_html(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://search.brave.com/search?" + urllib.parse.urlencode({"q": query})
    status, body = _fetch(url)
    return status, _anchors(body, ("brave.com", "search.brave.com"), limit)


def startpage_html(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://www.startpage.com/sp/search?" + urllib.parse.urlencode({"query": query})
    status, body = _fetch(url)
    return status, _anchors(body, ("startpage.com",), limit)


def mojeek_html(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://www.mojeek.com/search?" + urllib.parse.urlencode({"q": query})
    status, body = _fetch(url)
    return status, _anchors(body, ("mojeek.com",), limit)


def qwant_api(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://api.qwant.com/v3/search/web?" + urllib.parse.urlencode(
        {"q": query, "count": limit, "locale": "ar_EG", "offset": 0, "device": "desktop"})
    status, body = _fetch(url)
    rows: list[dict] = []
    try:
        payload = json.loads(body)
    except ValueError:
        return status, []
    for item in ((payload.get("data") or {}).get("result") or {}).get("items", []) or []:
        link = item.get("url") or ""
        title = item.get("title") or ""
        if link.startswith("http") and title:
            rows.append({"title": title, "url": link})
        if len(rows) >= limit:
            break
    return status, rows


def ecosia_html(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://www.ecosia.org/search?" + urllib.parse.urlencode({"q": query})
    status, body = _fetch(url)
    return status, _anchors(body, ("ecosia.org",), limit)


def yandex_html(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://yandex.com/search/?" + urllib.parse.urlencode({"text": query})
    status, body = _fetch(url)
    return status, _anchors(body, ("yandex.", "yastatic.net"), limit)


def _plain(text: str) -> str:
    """نص السنيبت من غير وسوم HTML وبمسافات نضيفة."""
    import html
    import re

    body = re.sub(r"<[^>]+>", " ", str(text or ""))
    return " ".join(html.unescape(body).split())


def wikipedia_api(query: str, limit: int) -> tuple[int, list[dict]]:
    url = "https://ar.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "list": "search", "srsearch": query,
         "srlimit": limit, "srprop": "snippet", "format": "json", "utf8": 1})
    status, body = _fetch(url, agent=WIKI_UA)
    rows: list[dict] = []
    try:
        payload = json.loads(body)
    except ValueError:
        return status, []
    for item in ((payload.get("query") or {}).get("search") or []):
        title = item.get("title") or ""
        if title:
            row = {"title": title,
                   "url": "https://ar.wikipedia.org/wiki/" + title.replace(" ", "_")}
            snippet = _plain(item.get("snippet") or "")
            if snippet:
                row["snippet"] = snippet
            rows.append(row)
        if len(rows) >= limit:
            break
    return status, rows


def google_news_rss(query: str, limit: int) -> tuple[int, list[dict]]:
    url = ("https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "ar", "gl": "EG", "ceid": "EG:ar"}))
    status, body = _fetch(url)
    return status, _rss(body, (), limit)


def bbc_arabic_rss(query: str, limit: int) -> tuple[int, list[dict]]:
    status, body = _fetch("https://feeds.bbci.co.uk/arabic/rss.xml")
    rows = _rss(body, (), 60)
    words = [w for w in query.split() if len(w) > 2]
    kept = [row for row in rows
            if not words or any(word in row["title"] for word in words)]
    return status, kept[:limit]


@dataclass(frozen=True)
class Source:
    name: str
    label: str
    kind: str
    fetch: Callable[[str, int], tuple[int, list[dict]]]
    retries: int = 1
    url: str = ""      # العنوان اللي بيتفحص أمنيًا قبل الطلب


SOURCES: tuple[Source, ...] = (
    Source("duckduckgo-lite", "DuckDuckGo lite (POST)", "web", ddg_lite_post, 2,
           "https://lite.duckduckgo.com/lite/"),
    Source("duckduckgo-html", "DuckDuckGo html", "web", ddg_html_get, 1,
           "https://html.duckduckgo.com/html/"),
    Source("brave", "Brave Search", "web", brave_html, 1, "https://search.brave.com/"),
    Source("startpage", "Startpage", "web", startpage_html, 1, "https://www.startpage.com/"),
    Source("mojeek", "Mojeek", "web", mojeek_html, 1, "https://www.mojeek.com/"),
    Source("qwant", "Qwant", "web", qwant_api, 1, "https://api.qwant.com/"),
    Source("ecosia", "Ecosia", "web", ecosia_html, 1, "https://www.ecosia.org/"),
    Source("yandex", "Yandex", "web", yandex_html, 1, "https://yandex.com/"),
    Source("wikipedia", "ويكيبيديا", "wiki", wikipedia_api, 1, "https://ar.wikipedia.org/"),
    Source("news", "أخبار RSS", "news", google_news_rss, 1, "https://news.google.com/"),
)


# ---- تقييم الصحة (على القرص) ----------------------------------------------

def _blank() -> dict:
    return {"ok": 0, "fail": 0, "consecutive_fails": 0,
            "last_ok_at": None, "last_block_at": None, "last_status": None}


def load_health() -> dict[str, dict]:
    try:
        with open(HEALTH_PATH, encoding="utf-8") as handle:
            stored = json.load(handle)
    except (OSError, ValueError):
        stored = {}
    health = {source.name: _blank() for source in SOURCES}
    for name, values in (stored or {}).items():
        if name in health and isinstance(values, dict):
            health[name].update({k: v for k, v in values.items() if k in health[name]})
    return health


def save_health(health: dict[str, dict]) -> None:
    try:
        os.makedirs(os.path.dirname(HEALTH_PATH), exist_ok=True)
        with open(HEALTH_PATH, "w", encoding="utf-8") as handle:
            json.dump(health, handle, ensure_ascii=False, indent=2)
    except OSError:
        pass      # التقييم مفيد مش حرج: فشل الكتابة مايوقفش البحث


def record(name: str, ok: bool, status: int | None = None) -> None:
    health = load_health()
    entry = health.setdefault(name, _blank())
    now = time.time()
    if ok:
        entry["ok"] = int(entry.get("ok") or 0) + 1
        entry["consecutive_fails"] = 0
        entry["last_ok_at"] = now
    else:
        entry["fail"] = int(entry.get("fail") or 0) + 1
        entry["consecutive_fails"] = int(entry.get("consecutive_fails") or 0) + 1
        if status in BLOCK_STATUSES:
            entry["last_block_at"] = now
    if status is not None:
        entry["last_status"] = status
    save_health(health)


def success_rate(entry: dict) -> float:
    ok = int(entry.get("ok") or 0)
    fail = int(entry.get("fail") or 0)
    total = ok + fail
    return (ok / total) if total else 0.0


def label_for(name: str) -> str:
    """الاسم المقروء للمصدر، عشان الرد يقول مصدره بالكلام."""
    for source in SOURCES:
        if source.name == str(name or ""):
            return source.label
    return ""


def ordered(health: dict[str, dict] | None = None) -> list[Source]:
    """الترتيب: الشغال الأول، والفاشل ٣ مرات ورا بعض آخر القايمة."""
    health = health or load_health()

    def key(source: Source):
        entry = health.get(source.name) or _blank()
        downgraded = 1 if int(entry.get("consecutive_fails") or 0) >= DOWNGRADE_AFTER else 0
        return (downgraded, -success_rate(entry), int(entry.get("consecutive_fails") or 0))

    return sorted(SOURCES, key=key)


def table(health: dict[str, dict] | None = None) -> list[dict]:
    health = health or load_health()
    rows = []
    for position, source in enumerate(ordered(health), start=1):
        entry = health.get(source.name) or _blank()
        rows.append({
            "rank": position, "name": source.name, "label": source.label,
            "kind": source.kind, "ok": entry.get("ok", 0), "fail": entry.get("fail", 0),
            "success_rate": round(100.0 * success_rate(entry), 1),
            "consecutive_fails": entry.get("consecutive_fails", 0),
            "last_status": entry.get("last_status"),
            "last_block_at": entry.get("last_block_at"),
        })
    return rows
