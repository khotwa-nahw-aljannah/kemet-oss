"""مراقب الروابط: اللينك اللي بيتعرض لازم يكون شغّال.

الروابط بتيجي من نتايج بحث، وبعضها بيموت أو بيترجع 404. اللي بيحصل قبل كده:
اللينك الميت كان بيتعرض زي الشغّال.

القاعدة هنا محافظة عن قصد:
- **404 أو 410** = ميت (بنتأكد مرتين قبل ما نحكم: HEAD وبعده GET).
- **أي حاجة تانية** (200، 403، 429، تايم أوت، خطأ شبكة) = مش ميت. مواقع كتير
  بترفض HEAD أو بتحجب السكربتات، فمنعرضهاش على إنها ميتة بسبب حاجة مش دليل.
- **مفيش تأخير للرد**: الفحص بيجري بالتوازي على أول كام لينك بس، بسقف زمني قصير.
"""

from __future__ import annotations

import asyncio
from typing import Any, Iterable

import httpx

from app import net_guard

DEAD_STATUSES = (404, 410)
TIMEOUT_SECONDS = 3.0
MAX_CHECKED = 4
AGENT = "Mozilla/5.0 (compatible; KEMET-link-check/1.0)"


async def _one(client: httpx.AsyncClient, url: str) -> bool:
    """True = شغّال، False = ميت بشكل مؤكد."""
    try:
        await net_guard.assert_public_url(url)
    except Exception:  # noqa: BLE001 — عنوان مش عام = مش بنفحصه ولا بنعرضه
        return False
    try:
        response = await client.head(url, headers={"user-agent": AGENT},
                                     follow_redirects=True, timeout=TIMEOUT_SECONDS)
        if response.status_code in DEAD_STATUSES:
            # تأكيد تاني بـGET: بعض المواقع بترجّع 404 لأي HEAD.
            response = await client.get(url, headers={"user-agent": AGENT},
                                        follow_redirects=True, timeout=TIMEOUT_SECONDS)
            return response.status_code not in DEAD_STATUSES
        return True
    except Exception:  # noqa: BLE001 — تايم أوت أو حجب: مش دليل على الموت
        return True


async def alive(urls: Iterable[str], *, transport: Any = None) -> dict[str, bool]:
    """حالة كل لينك: True شغّال، False ميت. أول `MAX_CHECKED` لينك بس."""
    targets = [str(url) for url in urls if str(url or "").startswith("http")]
    targets = targets[:MAX_CHECKED]
    if not targets:
        return {}
    async with httpx.AsyncClient(transport=transport) as client:
        results = await asyncio.gather(
            *(_one(client, url) for url in targets), return_exceptions=True
        )
    out: dict[str, bool] = {}
    for url, result in zip(targets, results):
        out[url] = True if isinstance(result, BaseException) else bool(result)
    return out


async def live_rows(rows: list[dict], *, transport: Any = None) -> tuple[list[dict], int]:
    """بيرجّع (الصفوف الشغالة، عدد اللي اتشال)."""
    if not rows:
        return rows, 0
    status = await alive((row.get("url") for row in rows), transport=transport)
    kept = [row for row in rows if status.get(str(row.get("url")), True)]
    return kept, len(rows) - len(kept)
