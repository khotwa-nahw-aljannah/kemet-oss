"""نقطة إدخال المفاتيح على نسخة شغالة — من غير ما المفتاح يظهر في أي نص.

الصفحة `GET /ops/runtime-settings` فيها خانتين كلمة سر: مفتاح الإدارة
(`KEMET_SETTINGS_SECRET`) وقيمة المفتاح. الاتنين بيتكتبوا في الصفحة نفسها،
مش في اللينك ومش في أي رسالة، وبعد الحفظ مفيش أي مكان بيرجّع القيمة.

`POST /ops/runtime-settings` بيقبل نفس الحقلين (form أو JSON) ومحتاج مفتاح
الإدارة في هيدر `x-kemet-ops-secret` أو في الحقل `secret`. لو
`KEMET_SETTINGS_SECRET` مش متظبّط، النقطة مقفولة (٤٠٣) — مش مفتوحة للكل.
"""

from __future__ import annotations

import secrets as secrets_module

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app import runtime_settings
from app.config import settings
from app.db import get_session

router = APIRouter(prefix="/ops/runtime-settings", tags=["ops"])

PAGE = """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>مفاتيح وقت التشغيل</title>
<style>
 body{{font-family:system-ui,sans-serif;max-width:38rem;margin:3rem auto;padding:0 1rem}}
 input{{display:block;width:100%;padding:.6rem;margin:.3rem 0 1rem;font-size:1rem}}
 button{{padding:.6rem 1.2rem;font-size:1rem}}
 .row{{display:flex;justify-content:space-between;padding:.3rem 0;border-bottom:1px solid #eee}}
 .ok{{color:#0a7}} .no{{color:#a40}}
</style></head><body>
<h1>مفاتيح وقت التشغيل</h1>
<p>القيمة بتتخزن مشفّرة، ومفيش مكان بيرجّعها بعد الحفظ.</p>
<form method="post">
  <label>مفتاح الإدارة (KEMET_SETTINGS_SECRET)</label>
  <input type="password" name="secret" autocomplete="off" required>
  <label>اسم المفتاح</label>
  <input name="key" value="{key}" required>
  <label>القيمة</label>
  <input type="password" name="value" autocomplete="off" required>
  <button type="submit">حفظ</button>
</form>
<h2>الحالة</h2>
{rows}
</body></html>
"""


def _admin_secret() -> str:
    return str(getattr(settings, "settings_secret", "") or "").strip()


def _authorised(supplied: str) -> bool:
    expected = _admin_secret()
    if not expected:
        return False
    return secrets_module.compare_digest(str(supplied or ""), expected)


def _status_rows() -> str:
    rows = []
    for key, state in runtime_settings.status()["keys"].items():
        css = "ok" if state["effective"] else "no"
        label = "متاح" if state["effective"] else "ناقص"
        source = "بيئة" if state["env"] else ("مخزّن" if state["stored"] else "—")
        rows.append(f'<div class="row"><span>{key}</span>'
                    f'<span class="{css}">{label} ({source})</span></div>')
    return "\n".join(rows)


async def _table_probe(session: AsyncSession) -> str:
    """حالة جدول المفاتيح نفسها، من غير أي قيمة.

    ١٨ ديسمبر ٢٠٢٦: الحفظ رجّع ٥٠٠ على النسخة الشغالة والحالة كانت بتقول
    «ناقص» من غير سبب، لأن القراءة بتسكت على أي خطأ قاعدة. السطر ده بيقول
    الجدول موجود ولا لأ وأعمدته إيه، وآخر خطأ إيه بالاسم بس.
    """
    from sqlalchemy import text

    parts: list[str] = []
    try:
        rows = (await session.execute(text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'public' "
            "AND table_name = 'kemet_runtime_settings' "
            "ORDER BY ordinal_position"))).all()
        columns = [str(row[0]) for row in rows]
        parts.append("أعمدة: " + (", ".join(columns) if columns else "مفيش جدول"))
    except Exception as error:  # noqa: BLE001 — تشخيص بس
        parts.append("قراءة الأعمدة فشلت: " + type(error).__name__)
        await session.rollback()
    try:
        await session.execute(text(
            "CREATE TABLE IF NOT EXISTS public.kemet_runtime_settings ("
            " key text PRIMARY KEY, value_enc text NOT NULL,"
            " updated_at timestamptz NOT NULL DEFAULT now())"))
        await session.rollback()
        parts.append("إنشاء الجدول: تمام")
    except Exception as error:  # noqa: BLE001 — تشخيص بس
        await session.rollback()
        parts.append("إنشاء الجدول فشل: " + type(error).__name__)
    return ('<div class="row"><span>الجدول</span><span class="no">'
            + " · ".join(parts) + "</span></div>")


STATUS_PROMPT = (
    '<form method="post" action="/ops/runtime-settings/status">'
    '<label>مفتاح الإدارة عشان تشوف حالة المفاتيح</label>'
    '<input type="password" name="secret" autocomplete="off" required>'
    '<button type="submit">اعرض الحالة</button>'
    '</form>'
)


@router.get("", response_class=HTMLResponse)
async def settings_page() -> str:
    """الفورم بس، من غير أي قائمة مفاتيح.

    ١٨ ديسمبر ٢٠٢٦: الصفحة كانت بتعرض أسماء المفاتيح المتظبّطة لأي حد يفتح
    اللينك، من غير أي تحقّق. القائمة بقت خلف مفتاح الإدارة (POST /status)،
    والصفحة دي مابتلمسش القاعدة أصلًا فمابتعلّقش طلب.
    """
    if not _admin_secret():
        raise HTTPException(status_code=403, detail="إعدادات وقت التشغيل مقفولة.")
    return PAGE.format(key="serper_api_key", rows=STATUS_PROMPT)


@router.post("/status", response_class=HTMLResponse)
async def settings_status(
    request: Request,
    secret: str = Form(""),
    session: AsyncSession = Depends(get_session),
) -> str:
    """حالة المفاتيح (متاح/ناقص بس، من غير أي قيمة) — بمفتاح الإدارة."""
    supplied = request.headers.get("x-kemet-ops-secret", "") or secret
    if not _admin_secret() or not _authorised(supplied):
        raise HTTPException(status_code=403, detail="مفتاح الإدارة غلط أو مش متظبّط.")
    await runtime_settings.refresh(session)
    probe = await _table_probe(session)
    return PAGE.format(key="serper_api_key",
                       rows=_status_rows() + probe)


@router.post("/search-trace")
async def search_trace(
    request: Request,
    query: str = Form(""),
    secret: str = Form(""),
) -> dict[str, object]:
    """خط سير البحث لسؤال واحد: مين اتجرّب، رجّع كام، وفين وقف.

    ١٨ ديسمبر ٢٠٢٦: قبول البحث كان بيرجّع «مفيش مصدر واضح» في ثانيتين،
    ولازم نشوف الطبقات بدل ما نخمّن. البحث هنا مش بياخد من حصة الطالب.
    """
    supplied = request.headers.get("x-kemet-ops-secret", "") or secret
    if not _authorised(supplied):
        raise HTTPException(status_code=403, detail="مفتاح الإدارة غلط أو مش متظبّط.")
    text = " ".join(str(query or "").split())
    if not text:
        raise HTTPException(status_code=400, detail="السؤال فاضي.")
    from app import web_search

    outcome = await web_search.search_outcome(text, exempt=True)
    return {
        "query": text,
        "status": outcome.status,
        "reason": outcome.reason,
        "providers": list(outcome.providers),
        "attempts": int(outcome.attempts),
        "count": len(outcome.results),
        "urls": [str(item.get("url") or "") for item in outcome.results[:8]],
    }


@router.post("")
async def save_setting(
    request: Request,
    key: str = Form(""),
    value: str = Form(""),
    secret: str = Form(""),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    supplied = request.headers.get("x-kemet-ops-secret", "") or secret
    if not _authorised(supplied):
        raise HTTPException(status_code=403, detail="مفتاح الإدارة غلط أو مش متظبّط.")

    body: dict[str, object] = {}
    if not key or not value:
        try:
            payload = await request.json()
        except Exception:  # noqa: BLE001 — الطلب form مش JSON
            payload = {}
        if isinstance(payload, dict):
            body = payload
            key = str(payload.get("key") or key)
            value = str(payload.get("value") or value)

    if str(key or "").strip() not in runtime_settings.KNOWN:
        raise HTTPException(status_code=400, detail="اسم مفتاح غير معروف.")
    if not str(value or "").strip():
        raise HTTPException(status_code=400, detail="قيمة فاضية.")

    try:
        await runtime_settings.set_value(session, key, value)
        await session.commit()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    # الحالة بس، من غير أي قيمة — لا في الرد ولا في السجل.
    return {"saved": True, "key": str(key).strip(),
            "status": runtime_settings.status()}
