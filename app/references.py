"""مصادر مراجع مجانية بلا مفتاح: كتب ومخطوطات ووثائق.

ويكيبيديا لوحدها بتخلّي المساعد رفيع في أي حاجة تاريخية/توثيقية/مرجعية.
الملف ده بيضيف مصدرين حقيقيين، الاتنين API رسمي مجاني بلا مفتاح وبيقبل
الاستخدام من سيرفر:

- **OpenLibrary** (أرشيف الإنترنت للكتب): `https://openlibrary.org/search.json`
- **Internet Archive**: `https://archive.org/advancedsearch.php`

كل نتيجة بترجع بعنوانها ولينك الصفحة الأصلية، عشان الرد يقدر يقول مصدره.
مفيش تخمين: استعلام فاضي أو استجابة غريبة = قائمة فاضية وسطر عربي مفهوم.
"""

from __future__ import annotations

import urllib.parse
from typing import Any

OPENLIBRARY_URL = "https://openlibrary.org/search.json"
ARCHIVE_URL = "https://archive.org/advancedsearch.php"
USER_AGENT = "KEMET/1.0 (assistant; +https://kemet.example)"
HTTP_TIMEOUT = 8.0


class ReferenceFailure(RuntimeError):
    """فشل مفهوم بيوصل للمستخدم بالعربي."""


def parse_openlibrary(payload: dict, limit: int = 5) -> list[dict[str, str]]:
    results = []
    for doc in (payload or {}).get("docs") or []:
        title = str(doc.get("title") or "").strip()
        key = str(doc.get("key") or "").strip()
        if not title or not key:
            continue
        authors = doc.get("author_name") or []
        results.append({
            "title": title,
            "author": ", ".join(str(name) for name in authors[:2]),
            "year": str(doc.get("first_publish_year") or ""),
            "url": "https://openlibrary.org" + key,
            "source": "OpenLibrary",
        })
        if len(results) >= limit:
            break
    return results


def parse_archive(payload: dict, limit: int = 5) -> list[dict[str, str]]:
    docs = (((payload or {}).get("response") or {}).get("docs")) or []
    results = []
    for doc in docs:
        identifier = str(doc.get("identifier") or "").strip()
        title = str(doc.get("title") or "").strip()
        if not identifier or not title:
            continue
        results.append({
            "title": title,
            "author": str(doc.get("creator") or ""),
            "year": str(doc.get("year") or ""),
            "url": f"https://archive.org/details/{urllib.parse.quote(identifier)}",
            "source": "Internet Archive",
        })
        if len(results) >= limit:
            break
    return results


async def _get(client: Any, url: str, params: dict) -> dict:
    response = await client.get(url, params=params,
                                headers={"User-Agent": USER_AGENT})
    if response.status_code != 200:
        raise ReferenceFailure(f"المصدر رجّع {response.status_code}.")
    try:
        return response.json()
    except Exception as error:  # noqa: BLE001 — صفحة HTML بدل JSON
        raise ReferenceFailure("المصدر رجّع رد مش مفهوم.") from error


async def openlibrary(query: str, *, client: Any, limit: int = 5) -> list[dict]:
    payload = await _get(client, OPENLIBRARY_URL,
                         {"q": query, "limit": str(limit)})
    return parse_openlibrary(payload, limit=limit)


async def archive(query: str, *, client: Any, limit: int = 5) -> list[dict]:
    payload = await _get(client, ARCHIVE_URL, {
        "q": query,
        "fl[]": ["identifier", "title", "creator", "year"],
        "rows": str(limit),
        "page": "1",
        "output": "json",
    })
    return parse_archive(payload, limit=limit)


async def search_references(query: str, *, client: Any = None,
                            limit: int = 4) -> dict:
    """كتب ووثائق عن الموضوع، بمصادرها. بترجّع ok=False لو مفيش حاجة."""
    text = " ".join(str(query or "").split())
    if not text:
        raise ReferenceFailure("محتاج موضوع أدوّر عليه.")
    import httpx

    owned = client is None
    client = client or httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True)
    try:
        for name, handler in (("OpenLibrary", openlibrary), ("Internet Archive", archive)):
            try:
                rows = await handler(text, client=client, limit=limit)
            except ReferenceFailure:
                continue
            except Exception:  # noqa: BLE001 — مصدر واقع: نجرب اللي بعده
                continue
            if rows:
                lines = []
                for row in rows:
                    extra = " · ".join(part for part in (row["author"], row["year"]) if part)
                    lines.append(f"- {row['title']}"
                                 + (f" ({extra})" if extra else "")
                                 + f"\n  {row['url']}")
                return {"ok": True, "results": rows, "source": name,
                        "text": f"من {name}:\n" + "\n".join(lines)}
        return {"ok": False, "results": [],
                "text": f"مالقيتش كتب أو وثائق عن «{text}»."}
    finally:
        if owned:
            await client.aclose()
