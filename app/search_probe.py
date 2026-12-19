"""فحص مزوّدي البحث من المضيف اللي الخدمة شغالة عليه فعلًا.

السؤال اللي بيفحصه: هل كيميت يقدر يبحث في الويب من مكان تشغيله الحقيقي؟ بعض
المزوّدين (DuckDuckGo، Mojeek) بيرجّعوا تحدي بوت لعناوين IP معيّنة، فالبحث
بيرجع فاضي رغم إن الشبكة شغالة. الفحص بيشتغل من جوّه الخدمة نفسها ويرجّع
أرقام لكل مزوّد، مش تخمين.

قراءة بس: مفيش بيانات مستخدم، مفيش كتابة، مفيش تعديل.
"""

from __future__ import annotations

import asyncio
from typing import Any

DEFAULT_QUESTION = "دستور مصر 1971"
PROVIDER_TIMEOUT_SECONDS = 8.0
TOTAL_BUDGET_SECONDS = 20.0


async def _one(name: str, handler, question: str, client: Any) -> tuple[str, dict]:
    try:
        rows = await asyncio.wait_for(
            handler(question, client=client), timeout=PROVIDER_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        return name, {"count": 0, "error": "timeout"}
    except Exception as error:  # noqa: BLE001 — مزوّد وقع: بنسجّله مش بنقف
        return name, {"count": 0, "error": type(error).__name__}
    rows = rows or []
    first = str(rows[0].get("url", "")) if rows else ""
    return name, {"count": len(rows), "first": first}


async def probe(question: str = DEFAULT_QUESTION, *,
                client: Any = None) -> dict[str, Any]:
    """أي مزوّد بيرد من المضيف ده، وكام نتيجة رجّع."""
    import httpx

    from app import web_search

    text = " ".join(str(question or "").split()) or DEFAULT_QUESTION
    owned = client is None
    client = client or httpx.AsyncClient(timeout=PROVIDER_TIMEOUT_SECONDS,
                                         follow_redirects=True)
    providers: dict[str, dict] = {}
    try:
        engines = (("duckduckgo", web_search._duckduckgo),
                   ("duckduckgo_lite", web_search._duckduckgo_lite),
                   ("mojeek", web_search._mojeek),
                   ("wikipedia", web_search._wikipedia))
        try:
            pairs = await asyncio.wait_for(
                asyncio.gather(*[_one(name, handler, text, client)
                                 for name, handler in engines]),
                timeout=TOTAL_BUDGET_SECONDS)
            providers = dict(pairs)
        except asyncio.TimeoutError:
            providers = {"error": {"count": 0, "error": "budget_exhausted"}}

        total = 0
        try:
            results = await asyncio.wait_for(
                web_search.search(text, client=client),
                timeout=PROVIDER_TIMEOUT_SECONDS)
            total = len(results or [])
        except Exception:  # noqa: BLE001
            total = 0

        reader: dict[str, Any] = {"ok": False, "chars": 0}
        try:
            from app import tools_extra

            page = await asyncio.wait_for(
                tools_extra.read_page_markdown(
                    {"url": "https://ar.wikipedia.org/wiki/دمياط"}),
                timeout=PROVIDER_TIMEOUT_SECONDS)
            body = str((page or {}).get("text") or "")
            reader = {"ok": bool(body.strip()), "chars": len(body)}
        except Exception as error:  # noqa: BLE001
            reader = {"ok": False, "chars": 0, "error": type(error).__name__}

        answering = [name for name, info in providers.items()
                     if int((info or {}).get("count") or 0) > 0]
        return {
            "question": text,
            "host": "service",
            "providers": providers,
            "answering": answering,
            "web_search_total": total,
            "page_reader": reader,
        }
    finally:
        if owned:
            await client.aclose()
