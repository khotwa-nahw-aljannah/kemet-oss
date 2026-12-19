"""فحص مزوّدي البحث من المضيف اللي بيتشغّل عليه.

التشغيل على النسخة اللي على Railway (أو أي مضيف تاني):

    python -m scripts.check_providers
    python -m scripts.check_providers "دستور مصر 1971"

بيطبع لكل مزوّد: بيرد ولا متحجّب (كود الرد)، وعدد النتايج، وأول رابط. الغرض
إن سؤال «DuckDuckGo بيرد من IP بتاع Railway؟» يتجاوب بأرقام من المضيف نفسه
بدل التخمين.
"""

from __future__ import annotations

import asyncio
import sys

import httpx

from app import web_search


async def main(question: str) -> int:
    print(f"السؤال: {question}")
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        for name, handler in (("duckduckgo", web_search._duckduckgo),
                              ("duckduckgo_lite", web_search._duckduckgo_lite),
                              ("mojeek", web_search._mojeek),
                              ("wikipedia", web_search._wikipedia)):
            try:
                rows = await handler(question, client=client)
            except Exception as error:  # noqa: BLE001 — الفحص مايقعش
                print(f"- {name}: استثناء ({type(error).__name__})")
                continue
            first = rows[0].get("url", "") if rows else ""
            print(f"- {name}: {len(rows)} نتيجة {first}")
        rows = await web_search.search(question, client=client)
        print(f"web.search الإجمالي: {len(rows)} نتيجة")
        for row in rows[:3]:
            print(f"   * {row.get('title', '')[:60]} — {row.get('url', '')[:90]}")

    from app import tools_extra

    try:
        result = await tools_extra.read_page_markdown(
            {"url": "https://ar.wikipedia.org/wiki/دمياط"})
        body = str(result.get("text") or "")
        print(f"web.page_markdown: {'شغال' if body.strip() else 'فاضي'} "
              f"({len(body)} حرف)")
    except Exception as error:  # noqa: BLE001
        print(f"web.page_markdown: استثناء ({type(error).__name__})")
    return 0


if __name__ == "__main__":
    argument = sys.argv[1] if len(sys.argv) > 1 else "دستور مصر 1971"
    raise SystemExit(asyncio.run(main(argument)))
