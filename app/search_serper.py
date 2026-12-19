"""Serper: نتايج جوجل بمفتاح، بعد الطبقات المجانية.

الطبقات المجانية (DuckDuckGo وMojeek وويكيبيديا) بترجّع صفر أو مقالات مالهاش
علاقة لسؤال زي «سعر لابتوب Lenovo في مصر» أو «سعر الدولار النهاردة». Serper
بيرجّع نتايج جوجل نفسها، وده اللي بيلاقي صفحات المتاجر المصرية.

١٨ ديسمبر ٢٠٢٦ — قياس من المتصفح على نفس السؤالين: جوجل/برايف رجّعوا
ts3era وConnect4Techs بسعر اللابتوب، وegyin وinvesting بسعر الدولار.
حساب Serper المجاني ٢٥٠٠ استعلام من غير كارت، ومقسوم مع بوت خطوة بنفس
عدّاد الحصة اليومية.
"""

from __future__ import annotations

import os
from typing import Any

ENDPOINT = "https://google.serper.dev/search"
HTTP_TIMEOUT = 12.0
# السوق واللغة: طالب مصري بيسأل بالعربي عن أسعار مصر.
COUNTRY = "eg"
LANGUAGE = "ar"


def api_key() -> str:
    """البيئة الأول، وبعدها المفتاح المخزّن في إعدادات وقت التشغيل."""
    from app import runtime_settings
    from app.config import settings

    value = str(getattr(settings, "serper_api_key", "") or "").strip()
    if value:
        return value
    override = runtime_settings.env_override("serper_api_key")
    if override:
        return override
    return runtime_settings.cached("serper_api_key").strip()


def available() -> bool:
    return bool(api_key())


def parse(payload: dict, limit: int = 5) -> list[dict[str, str]]:
    """نتايج جوجل العضوية بس: إعلان مدفوع مش مصدر لسعر."""
    results: list[dict[str, str]] = []
    for item in (payload or {}).get("organic") or []:
        title = str(item.get("title") or "").strip()
        url = str(item.get("link") or "").strip()
        if not title or not url.startswith("http"):
            continue
        snippet = " ".join(str(item.get("snippet") or "").split())[:240]
        results.append({"title": title, "url": url, "snippet": snippet})
        if len(results) >= max(1, int(limit)):
            break
    return results


async def search(query: str, *, client: Any = None, limit: int = 5,
                 key: str | None = None, spend: bool = True,
                 product: str = "kemet") -> list[dict[str, str]]:
    """بحث Serper. بيرجّع [] عند أي فشل — مش بيرمي ومش بيخترع."""
    token = (key if key is not None else api_key()).strip()
    if not token:
        # مفتاح اتخزن من صفحة الإدارة في عملية تانية: الكاش المحلي لسه فاضي،
        # فبنقرا الجدول مرة قبل ما نسيب الطبقة. (١٨ ديسمبر ٢٠٢٦)
        from app import runtime_settings

        try:
            await runtime_settings.refresh()
        except Exception:  # noqa: BLE001 — قاعدة واقعة: مفيش مفتاح
            pass
        token = api_key().strip()
    text = " ".join(str(query or "").split())
    if not token or not text:
        return []

    if spend:
        from app import search_budget

        budget = await search_budget.try_spend(product=product)
        if not budget.get("allowed"):
            return []

    import httpx

    owned = client is None
    client = client or httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True)
    try:
        response = await client.post(
            ENDPOINT,
            json={"q": text, "gl": COUNTRY, "hl": LANGUAGE,
                  "num": max(1, int(limit))},
            headers={"X-API-KEY": token, "content-type": "application/json"},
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
