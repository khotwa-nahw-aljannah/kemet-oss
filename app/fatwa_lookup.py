"""فتوى من دار الإفتاء المصرية أولًا، وبعدها إسلام ويب — بمصدر مسمّى لكل واحدة.

المشكلة: حارس الفتوى كان بيقول «روح اسأل دار الإفتاء» وخلاص. أحمد عايز كيميت
يجيب الحكم نفسه ويبسطه من المصدر، بلينك، ومن غير ما يفتي من نفسه.

القواعد:
- دار الإفتاء المصرية الأول، وإسلام ويب تاني لو دار الإفتاء ملقيتش.
- كل فتوى بتتعرض بمصدرها صريح ولينكها — ممنوع خلط أو تلخيص حكم واحد من الاتنين.
- لو الاتنين لقوا فتاوى، الاتنين بيتعرضوا بسطر لكل واحدة، والقرار للطالب.
- لما المصدر يبقى إسلام ويب، بيتقال سطر سياق محايد: دار الإفتاء (المؤشر العالمي
  للفتوى) حذّرت سنة ٢٠١٩ من فتاوى الموقع ووصفتها بأنها غير منضبطة. السطر ده
  منقول من تغطية صحفية للتحذير (الإمارات اليوم ١ أغسطس ٢٠١٩، اليوم السابع ٣٠
  أكتوبر ٢٠١٩)، مش تقييم من عندنا.
- مفيش نتيجة في الاتنين: «ملقيتش فتوى» — بلا تخمين.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, quote_plus, urlparse

SEARCH_URL = "https://html.duckduckgo.com/html/?q="
MAX_TEXT = 6000
MAX_HITS = 3

SOURCES: tuple[dict, ...] = (
    {"key": "dar_alifta", "label": "دار الإفتاء المصرية", "site": "dar-alifta.org"},
    {"key": "islamweb", "label": "إسلام ويب", "site": "islamweb.net"},
)

ISLAMWEB_CONTEXT = (
    "سياق: دار الإفتاء المصرية (المؤشر العالمي للفتوى) حذّرت سنة ٢٠١٩ من فتاوى "
    "موقع إسلام ويب ووصفتها بأنها غير منضبطة."
)

_LINK = re.compile(r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_TAGS = re.compile(r"<[^>]+>")


def search_url(question: str, site: str = SOURCES[0]["site"]) -> str:
    return SEARCH_URL + quote_plus(f"site:{site} {str(question or '').strip()}")


def clean(text: str | None) -> str:
    return " ".join(_TAGS.sub(" ", str(text or "")).split())


def extract_links(html: str | None, site: str = SOURCES[0]["site"],
                  limit: int = MAX_HITS) -> list[dict]:
    """لينكات نتايج البحث مع عنوانها، وروابط الموقع المطلوب بس."""
    found: list[dict] = []
    for match in _LINK.finditer(str(html or "")):
        href, title = match.group(1), clean(match.group(2))
        if href.startswith("//duckduckgo.com/l/") or "uddg=" in href:
            query = parse_qs(urlparse("https:" + href if href.startswith("//") else href).query)
            href = (query.get("uddg") or [""])[0]
        host = urlparse(href).netloc.lower()
        if site not in host:
            continue
        if not href or href in [item["url"] for item in found]:
            continue
        found.append({"url": href, "title": title})
        if len(found) >= limit:
            break
    return found


def page_text(html: str | None) -> str:
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", str(html or ""), flags=re.S | re.I)
    return clean(raw)[:MAX_TEXT]


def summary_prompt(url: str, text: str, label: str) -> str:
    """سطر النظام اللي بيتحط مع نتيجة فتوى واحدة."""
    context = f" {ISLAMWEB_CONTEXT}" if label == SOURCES[1]["label"] else ""
    return (
        f"دي فتوى من {label} للطلب ده. اكتب الحكم وسببه بس في ٣–٦ سطور بالعامية "
        f"المصرية، وحط المصدر صريح «{label}» ولينك الفتوى ({url}) في آخر سطر.{context} "
        "ممنوع تفتي من نفسك، وممنوع توسّع أو تقيّد الحكم، وممنوع تخلط بين مصدرين "
        "في حكم واحد. لو الفتوى مش عن نفس السؤال، قول إن دي أقرب فتوى لقيتها."
    )


def both_prompt(labels: list[str]) -> str:
    return (
        f"لقيت فتاوى من أكتر من مصدر ({'، '.join(labels)}). اعرض كل واحدة في سطر "
        "لوحدها بمصدرها ولينكها، من غير ما تدمجهم في حكم واحد ومن غير ترجيح — "
        "وسيب القرار للطالب. ولو المصدر إسلام ويب، اذكر سطر السياق المحايد."
    )


def no_result_text() -> str:
    return ("ملقيتش فتوى في دار الإفتاء المصرية ولا إسلام ويب عن السؤال ده — "
            "اسأل دار الإفتاء أو شيخ تثق فيه.")


async def lookup_source(client, question: str, source: dict) -> dict | None:
    """أول فتوى من مصدر واحد، أو None."""
    from app import net_guard

    results = await net_guard.get_public(client, search_url(question, source["site"]))
    for link in extract_links(results.text or "", source["site"]):
        if not net_guard.is_public_http(link["url"]):
            continue
        page = await net_guard.get_public(client, link["url"])
        if page.status_code >= 400:
            continue
        text = page_text(page.text or "")
        if len(text) < 120:
            continue
        return {"source": source["label"], "url": link["url"],
                "title": link["title"], "text": text}
    return None


async def lookup(question: str) -> dict:
    """دور في المصدرين بالترتيب. بيرجّع {found, findings[], missing[], text}."""
    import httpx

    findings: list[dict] = []
    missing: list[str] = []
    async with httpx.AsyncClient(
        timeout=15.0,
        headers={"user-agent": "KEMET-study-assistant/1.0 "
                               "(https://kemet.example; kemet-bot@example.com) httpx"},
    ) as client:
        for source in SOURCES:
            found = await lookup_source(client, question, source)
            if found:
                findings.append(found)
            else:
                missing.append(source["label"])
    return {
        "found": bool(findings),
        "findings": findings,
        "missing": missing,
        "text": no_result_text() if not findings else "",
    }
