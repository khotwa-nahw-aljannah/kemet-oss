"""بحث حيّ على الويب — من غير مفتاح، ومن غير تخمين.

الوحدة دي بتفصل تلات حاجات: المصادر (إيه المتاح ومجاني ولا لأ)، التحليل
(تحويل رد المصدر لنتايج)، والترتيب (إيه اللي يتقال للمستخدم). الاتصال
نفسه بيتحط من بره، فالتجربة كلها بتتختبر من غير شبكة.

قاعدة الصدق هنا واحدة: لو مفيش نتيجة، بنقول «مش لاقي» — مش بنخترع
مصدر، ومش بنقول «بحثت» لو البحث ما اتنفذش.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import quote, urlparse

from . import server_privacy

WIKIPEDIA_AR = "https://ar.wikipedia.org/w/api.php"


@dataclass(frozen=True)
class Source:
    name: str
    endpoint: str
    needs_key: bool
    free: bool
    source_url: str
    note: str = ""


SOURCES: tuple[Source, ...] = (
    Source("wikipedia-ar", WIKIPEDIA_AR, False, True,
           "https://www.mediawiki.org/wiki/API:Search",
           "API رسمية لموسوعة ويكيبيديا، من غير مفتاح"),
    Source("searxng", "", False, True, "https://docs.searxng.org/dev/search_api.html",
           "محرك بحث مفتوح المصدر بيتسطّب عندك؛ العنوان من KEMET_SEARX_URL"),
)


@dataclass(frozen=True)
class Result:
    title: str
    url: str
    snippet: str
    source: str


@dataclass
class Outcome:
    ok: bool
    results: list[Result] = field(default_factory=list)
    used: tuple[str, ...] = ()
    reason: str = ""

    @property
    def empty(self) -> bool:
        return not self.results


def wikipedia_url(query: str, limit: int = 5) -> str:
    params = {
        "action": "query", "list": "search", "format": "json",
        "srsearch": query, "srlimit": str(limit), "utf8": "1",
    }
    return WIKIPEDIA_AR + "?" + "&".join(f"{k}={quote(str(v))}" for k, v in params.items())


def parse_wikipedia(payload, source: str = "wikipedia-ar") -> list[Result]:
    out: list[Result] = []
    query = payload.get("query") if isinstance(payload, dict) else None
    items = query.get("search") if isinstance(query, dict) else None
    for item in items or []:
        if not isinstance(item, dict):
            continue
        title = (item.get("title") or "").strip()
        if not title:
            continue
        page = "https://ar.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))
        snippet = _strip_tags(item.get("snippet") or "")
        out.append(Result(title, page, snippet, source))
    return out


def _strip_tags(text: str) -> str:
    out, inside = [], False
    for ch in text:
        if ch == "<":
            inside = True
        elif ch == ">":
            inside = False
        elif not inside:
            out.append(ch)
    return "".join(out).replace("&quot;", '"').replace("&amp;", "&").strip()


SAFE_SCHEMES = ("http", "https")


def safe_result_url(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    return parsed.scheme in SAFE_SCHEMES and bool(parsed.netloc)


def parse_searx(payload, source: str = "searxng") -> list[Result]:
    out: list[Result] = []
    items = payload.get("results") if isinstance(payload, dict) else None
    for item in items or []:
        if not isinstance(item, dict):
            continue
        url = (item.get("url") or "").strip()
        title = (item.get("title") or "").strip()
        if not url or not title or not safe_result_url(url):
            continue          # javascript:/file: مش هتوصل للمستخدم ولا للوكيل
        content = _strip_tags(item.get("content") or "")
        out.append(Result(title, url, content, source))
    return out


def domain_of(url: str) -> str:
    return (urlparse(url).netloc or "").lower().removeprefix("www.")


def rank(results: list[Result], query: str, *, limit: int = 5,
         per_domain: int | None = None) -> list[Result]:
    """ترتيب مفهوم: تطابق العنوان، وبعدين تطابق المقتطف، وبعدين تنويع المصادر.

    سقف النطاق بيتوسّع لما المصدر واحد (ويكيبيديا مثلًا)، وإلا limit=5 بيطلع ٢.
    """
    from .memory import normalise as _normalise

    words = _normalise(query)
    if not words:
        words = [w for w in (query or "").lower().split() if len(w) > 1]
    if per_domain is None:
        per_domain = 2

    def score(result: Result) -> float:
        title = " ".join(_normalise(result.title))
        snippet = " ".join(_normalise(result.snippet))
        value = 0.0
        for word in words:
            if word in title:
                value += 2.0
            elif word in snippet:
                value += 1.0
        if result.snippet:
            value += 0.2
        return value

    seen_urls: set[str] = set()
    seen_domains: dict[str, int] = {}
    ordered = sorted(results, key=lambda r: (-score(r), r.title))
    out: list[Result] = []
    for result in ordered:
        if result.url in seen_urls:
            continue
        domain = domain_of(result.url)
        if seen_domains.get(domain, 0) >= per_domain:
            continue
        seen_urls.add(result.url)
        seen_domains[domain] = seen_domains.get(domain, 0) + 1
        out.append(result)
        if len(out) >= limit:
            break
    return out


def search(query: str, transport=None, *, sources: tuple[Source, ...] = SOURCES,
           limit: int = 5, searx_url: str = "") -> Outcome:
    """``transport(url)`` يرجّع JSON. من غيره مفيش اتصال، وبنقول كده."""
    query = (query or "").strip()
    if not query:
        return Outcome(False, [], (), "مفيش كلام أبحث بيه")
    if server_privacy.needs_device(query):
        return Outcome(False, [], (), "السؤال ده عن حاجة على جهازه — بيتنفّذ عنده مش هنا")
    # البحث بيطلع لطرف تالت: مفيش أرقام ولا إيميلات ولا معرّفات، وكلمات مفتاحية بس.
    clean_query = " ".join(server_privacy.redact(query).split()[:8])
    if not clean_query:
        return Outcome(False, [], (), "مفيش كلام أبحث بيه")
    query = clean_query
    if transport is None:
        return Outcome(False, [], (), "مفيش اتصال بالشبكة")

    used: list[str] = []
    collected: list[Result] = []
    last_error = ""
    connection_failed = False
    for source in sources:
        if source.name == "searxng":
            if not searx_url:
                continue
            url = searx_url.rstrip("/") + "/search?format=json&q=" + quote(query)
            parser = parse_searx
        elif source.name == "wikipedia-ar":
            url = wikipedia_url(query, limit)
            parser = parse_wikipedia
        else:
            continue
        try:
            payload = transport(url)
            parsed = parser(payload)      # التحليل جوّه الحماية كمان
        except Exception:
            connection_failed = True
            last_error = source.name
            continue
        used.append(source.name)
        collected.extend(parsed)

    if not collected:
        if connection_failed and not used:
            return Outcome(False, [], tuple(used), "فشل الاتصال")
        return Outcome(False, [], tuple(used), last_error or "مفيش نتايج")
    # مصدر واحد (ويكيبيديا مثلًا) معناه نطاق واحد: السقف بيتوسّع وإلا هنرجع نتيجتين.
    per_domain = limit if len(used) == 1 else None
    return Outcome(True, rank(collected, query, limit=limit, per_domain=per_domain),
                   tuple(used))


def answer_line(outcome: Outcome) -> str:
    """اللي بيتقال للمستخدم عن البحث — بلا مبالغة."""
    if outcome.ok:
        return f"لقيت {len(outcome.results)} مصدر."
    if outcome.reason == "مفيش اتصال بالشبكة":
        return "مش قادر أبحث دلوقتي (مفيش اتصال)."
    if outcome.reason == "مفيش كلام أبحث بيه":
        return "اكتب السؤال وأنا أدور عليه."
    if outcome.reason == "فشل الاتصال":
        return "حاولت أبحث والاتصال فشل — مش هقول إن مفيش نتايج."
    if outcome.reason.startswith("السؤال ده عن حاجة على جهازه"):
        return outcome.reason
    return "دورت وملقتش حاجة أستند عليها."


def citations(outcome: Outcome) -> list[str]:
    return [f"{r.title} — {r.url}" for r in outcome.results]
