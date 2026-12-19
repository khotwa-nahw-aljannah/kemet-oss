"""Tavily: الطبقة الأخيرة في البحث — بمفتاح، وبسقف يومي.

الترتيب مقصود: ويكيبيديا ومصادر المراجع مجانية وبلا حدود، فبتتسأل الأول.
Tavily بيتسأل بس لما الاتنين ما يلاقوش حاجة، لأن حسابه مشترك مع بوت خطوة
وألف بحث شهريًا مش كتير.

لو Tavily مالقاش حاجة، أو السقف اليومي خلص، أو المفتاح مش موجود، بترجّع
قائمة فاضية. الرد وقتها بيقول «مالقيتش» بصراحة — مفيش ملء فراغ من ذاكرة
الموديل ومش بيتباع على إنه نتيجة بحث.
"""

from __future__ import annotations

import os
from typing import Any

ENDPOINT = "https://api.tavily.com/search"
HTTP_TIMEOUT = 10.0


def api_key() -> str:
    """البيئة أول، وبعدها المفتاح المخزّن في إعدادات وقت التشغيل."""
    from app import runtime_settings
    from app.config import settings

    value = str(getattr(settings, "tavily_api_key", "") or "").strip()
    if value:
        return value
    override = runtime_settings.env_override("tavily_api_key")
    if override:
        return override
    return runtime_settings.cached("tavily_api_key").strip()


def available() -> bool:
    return bool(api_key())


def parse(payload: dict, limit: int = 5) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    for item in (payload or {}).get("results") or []:
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        if not title or not url.startswith("http"):
            continue
        results.append({
            "title": title,
            "url": url,
            "snippet": " ".join(str(item.get("content") or "").split())[:240],
        })
        if len(results) >= max(1, int(limit)):
            break
    return results


async def search(query: str, *, client: Any = None, limit: int = 5,
                 key: str | None = None, spend: bool = True) -> list[dict[str, str]]:
    """بحث Tavily. بيرجّع [] عند أي فشل — مش بيرمي ومش بيخترع."""
    token = (key if key is not None else api_key()).strip()
    text = " ".join(str(query or "").split())
    if not token or not text:
        return []

    if spend:
        from app import search_budget

        budget = await search_budget.try_spend()
        if not budget.get("allowed"):
            return []

    import httpx

    owned = client is None
    client = client or httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True)
    try:
        response = await client.post(
            ENDPOINT,
            json={"query": text, "max_results": max(1, int(limit)),
                  "search_depth": "basic", "include_answer": False},
            headers={"Authorization": f"Bearer {token}",
                     "content-type": "application/json"},
        )
        if response.status_code != 200:
            return []
        try:
            payload = response.json()
        except Exception:  # noqa: BLE001 — رد مش JSON
            return []
        return parse(payload, limit=limit)
    except Exception:  # noqa: BLE001 — شبكة واقعة: مفيش نتايج
        return []
    finally:
        if owned:
            await client.aclose()
