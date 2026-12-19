"""أدوات إضافية: كلها مجانية بلا مفتاح، كل واحدة ليها timeout صريح ولينك مصدر.

القاعدة: أي فشل بيرجع نص قصير بيقول «مالقيتش» — مفيش استثناء بيعلّق الرد،
ومفيش اختراع نتيجة.
"""

from __future__ import annotations

import datetime as _dt
import os
import re
import urllib.parse

TIMEOUT = float(os.environ.get("KEMET_TOOL_TIMEOUT", "8") or 8)
UA = "KEMET-study-assistant/1.0 (https://kemet.example; kemet-bot@example.com)"
MAX_TOOL_CALLS_PER_REPLY = 3


class ToolFailure(Exception):
    """فشل نظيف: بيتحول لرسالة قصيرة بدل ما يوقع الرد."""


async def _get_json(url: str) -> dict:
    import httpx

    try:
        # aladhan بيرد 302 على timingsByCity — من غير follow_redirects الأداة تفشل.
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"user-agent": UA,
                                              "accept": "application/json"}) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()
    except Exception as error:  # noqa: BLE001 — أي فشل شبكة = مفيش نتيجة
        raise ToolFailure(f"الخدمة مش بترد دلوقتي ({type(error).__name__})") from None


async def _get_text(url: str) -> str:
    import httpx

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True,
                                     headers={"user-agent": UA}) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.text
    except Exception as error:  # noqa: BLE001
        raise ToolFailure(f"الصفحة مش بتفتح دلوقتي ({type(error).__name__})") from None


def _clip(text: str, limit: int = 600) -> str:
    body = re.sub(r"\s+", " ", str(text or "")).strip()
    return body if len(body) <= limit else body[:limit].rstrip() + "…"


# ===== القرآن =====

async def quran_ayah(payload: dict | None = None) -> dict:
    payload = payload or {}
    surah = int(payload.get("surah") or 0)
    ayah = int(payload.get("ayah") or 0)
    if not (1 <= surah <= 114) or ayah < 1:
        raise ToolFailure("محتاج رقم سورة (١–١١٤) ورقم آية صحيح")
    url = f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}"
    data = (await _get_json(url)).get("data") or {}
    text = str(data.get("text") or "").strip()
    if not text:
        raise ToolFailure("الآية مش موجودة في المصدر")
    name = str((data.get("surah") or {}).get("name") or surah)
    return {"text": f"{name} · آية {ayah}: {_clip(text, 400)}", "source": url,
            "surah": surah, "ayah": ayah}


async def quran_surah(payload: dict | None = None) -> dict:
    payload = payload or {}
    surah = int(payload.get("surah") or 0)
    if not (1 <= surah <= 114):
        raise ToolFailure("محتاج رقم سورة من ١ لـ١١٤")
    url = f"https://api.alquran.cloud/v1/surah/{surah}"
    data = (await _get_json(url)).get("data") or {}
    ayahs = data.get("ayahs") or []
    if not ayahs:
        raise ToolFailure("السورة مش موجودة في المصدر")
    head = " ".join(str(item.get("text") or "") for item in ayahs[:3])
    return {"text": (f"{data.get('name')} · {len(ayahs)} آية · أولها: {_clip(head, 300)}"),
            "source": url, "surah": surah, "ayah_count": len(ayahs)}


async def quran_search(payload: dict | None = None) -> dict:
    payload = payload or {}
    query = str(payload.get("query") or "").strip()
    if not query:
        raise ToolFailure("محتاج كلمة أدوّر بيها")
    url = f"https://api.alquran.cloud/v1/search/{urllib.parse.quote(query)}/all/ar"
    data = (await _get_json(url)).get("data") or {}
    matches = data.get("matches") or []
    if not matches:
        raise ToolFailure(f"مالقيتش «{query}» في المصدر")
    first = matches[0]
    return {"text": (f"«{query}» ظهرت في {data.get('count')} موضع · "
                     f"أولها ({first.get('surah', {}).get('name')} "
                     f"{first.get('numberInSurah')}): {_clip(first.get('text'), 300)}"),
            "source": url, "count": int(data.get("count") or len(matches))}


# ===== مواقيت وصلاة =====

async def prayer_times(payload: dict | None = None) -> dict:
    payload = payload or {}
    city = str(payload.get("city") or "Cairo").strip()
    country = str(payload.get("country") or "Egypt").strip()
    url = ("https://api.aladhan.com/v1/timingsByCity?city="
           f"{urllib.parse.quote(city)}&country={urllib.parse.quote(country)}&method=5")
    data = (await _get_json(url)).get("data") or {}
    timings = data.get("timings") or {}
    if not timings:
        raise ToolFailure("مفيش مواقيت للمدينة دي في المصدر")
    wanted = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]
    parts = [f"{key} {str(timings.get(key, '')).split()[0]}" for key in wanted
             if timings.get(key)]
    return {"text": f"مواقيت {city}: " + " · ".join(parts), "source": url,
            "timings": {key: str(timings.get(key, "")).split()[0] for key in wanted}}


async def qibla_direction(payload: dict | None = None) -> dict:
    payload = payload or {}
    try:
        latitude = float(payload.get("lat"))
        longitude = float(payload.get("lon"))
    except (TypeError, ValueError):
        raise ToolFailure("محتاج إحداثيات: lat و lon") from None
    url = f"https://api.aladhan.com/v1/qibla/{latitude}/{longitude}"
    data = (await _get_json(url)).get("data") or {}
    if "direction" not in data:
        raise ToolFailure("المصدر مرجّعش اتجاه القبلة")
    return {"text": f"اتجاه القبلة {round(float(data['direction']), 1)}° من الشمال",
            "source": url, "degrees": round(float(data["direction"]), 1)}


async def hijri_date(payload: dict | None = None) -> dict:
    payload = payload or {}
    raw = str(payload.get("date") or "").strip()
    if raw:
        try:
            day = _dt.datetime.strptime(raw, "%Y-%m-%d")
        except ValueError:
            raise ToolFailure("التاريخ لازم يكون بالشكل YYYY-MM-DD") from None
    else:
        day = _dt.datetime.now()
    url = f"https://api.aladhan.com/v1/gToH?date={day.strftime('%d-%m-%Y')}"
    data = (await _get_json(url)).get("data") or {}
    hijri = data.get("hijri") or {}
    if not hijri:
        raise ToolFailure("المصدر مرجّعش تاريخ هجري")
    return {"text": (f"{day.strftime('%Y-%m-%d')} = "
                     f"{hijri.get('day')} {hijri.get('month', {}).get('ar')} "
                     f"{hijri.get('year')} هـ"),
            "source": url, "hijri": hijri}


# ===== ترجمة وصور وصفحات =====

async def translate_text(payload: dict | None = None) -> dict:
    payload = payload or {}
    text = str(payload.get("text") or "").strip()
    if not text:
        raise ToolFailure("محتاج نص أترجمه")
    source = str(payload.get("src") or "en").strip().lower()
    target = str(payload.get("dst") or "ar").strip().lower()
    url = ("https://api.mymemory.translated.net/get?q="
           f"{urllib.parse.quote(text[:450])}&langpair={source}|{target}")
    data = await _get_json(url)
    translated = str((data.get("responseData") or {}).get("translatedText") or "").strip()
    if not translated:
        raise ToolFailure("الترجمة رجعت فاضية")
    # MyMemory بيرجّع الحروف العربية في صورتها العرضية (U+FEFx) — لازم ترجع لعادية.
    import unicodedata

    translated = unicodedata.normalize("NFKC", translated)
    # جودة MyMemory متوسطة («hello» رجعت «لاها»)، فالنتيجة بتتقال كترجمة آلية.
    return {"text": f"(ترجمة آلية — راجعها) {_clip(translated, 480)}", "source": url,
            "from": source, "to": target, "machine": True}


async def read_page_markdown(payload: dict | None = None) -> dict:
    payload = payload or {}
    url = str(payload.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ToolFailure("محتاج لينك كامل يبدأ بـ http")
    reader = f"https://r.jina.ai/{url}"
    body = await _get_text(reader)
    if not body.strip():
        raise ToolFailure("الصفحة رجعت فاضية")
    return {"text": _clip(body, 1200), "source": url, "reader": reader}


async def latex_image(payload: dict | None = None) -> dict:
    payload = payload or {}
    expression = str(payload.get("expr") or "").strip()
    if not expression:
        raise ToolFailure("محتاج معادلة LaTeX")
    encoded = urllib.parse.quote(expression)
    url = f"https://latex.codecogs.com/png.image?\\dpi{{150}} {encoded}"
    return {"text": f"صورة المعادلة جاهزة على اللينك: {url}", "source": url,
            "image_url": url}


async def normalize_arabic(payload: dict | None = None) -> dict:
    """تطبيع عربي محلي (بدون CAMeL): همزات/تاء مربوطة/تشكيل/تطويل/أرقام هندية."""
    payload = payload or {}
    text = str(payload.get("text") or "")
    if not text.strip():
        raise ToolFailure("محتاج نص أطبّعه")
    result = re.sub(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]", "", text)
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"),
                           ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        result = result.replace(source, target)
    result = re.sub(r"\s+", " ", result).strip()
    return {"text": result, "source": "محلي"}

# ===== طقس وأخبار وعملات (بلا مفتاح) =====

async def weather_now(payload: dict | None = None) -> dict:
    """حالة الجو دلوقتي لمدينة: open-meteo (جغرافيا + طقس)، بلا مفتاح."""
    payload = payload or {}
    city = str(payload.get("city") or "Cairo").strip()
    geo_url = ("https://geocoding-api.open-meteo.com/v1/search?name="
               f"{urllib.parse.quote(city)}&count=1&language=ar")
    geo = await _get_json(geo_url)
    results = geo.get("results") or []
    if not results:
        raise ToolFailure(f"مالقيتش مدينة اسمها «{city}»")
    place = results[0]
    lat, lon = place.get("latitude"), place.get("longitude")
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code")
    data = (await _get_json(url)).get("current") or {}
    if "temperature_2m" not in data:
        raise ToolFailure("مصدر الطقس مرجّعش درجة حرارة")
    codes = {0: "صافي", 1: "صافي تقريبًا", 2: "غيوم متفرقة", 3: "غايم",
             45: "شبورة", 51: "رزاز خفيف", 61: "مطر خفيف", 63: "مطر",
             65: "مطر غزير", 80: "زخات مطر", 95: "رعد وبرق"}
    state = codes.get(int(data.get("weather_code") or -1), "حالة مش معروفة")
    return {"text": (f"{place.get('name')}: {data['temperature_2m']}° · {state} · "
                     f"رطوبة {data.get('relative_humidity_2m')}٪ · "
                     f"ريح {data.get('wind_speed_10m')} كم/س"),
            "source": url, "city": place.get("name"),
            "temperature_c": data.get("temperature_2m"), "state": state,
            # الرطوبة والريح جزء من البيانات اللي النص اتبنى عليها، مش زينة.
            "humidity_pct": data.get("relative_humidity_2m"),
            "wind_kmh": data.get("wind_speed_10m")}


async def news_headlines(payload: dict | None = None) -> dict:
    """عناوين آخر الأخبار من خلاصة RSS عربية — قراءة RSS مش كشط صفحات."""
    import xml.etree.ElementTree as ET

    payload = payload or {}
    feed = str(payload.get("feed") or "bbc").strip().lower()
    feeds = {
        "bbc": "https://feeds.bbci.co.uk/arabic/rss.xml",
        "aljazeera": "https://www.aljazeera.net/aljazeera/rss",
    }
    url = feeds.get(feed)
    if not url:
        raise ToolFailure(f"مفيش خلاصة اسمها «{feed}» (متاح: {', '.join(feeds)})")
    body = await _get_text(url)
    if "<rss" not in body and "<feed" not in body:
        raise ToolFailure("الخلاصة رجعت مش RSS")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise ToolFailure("الخلاصة مش مفهومة") from None
    items = root.findall(".//item")[: int(payload.get("limit") or 5)]
    if not items:
        raise ToolFailure("الخلاصة فاضية دلوقتي")
    titles = [(item.findtext("title") or "").strip() for item in items]
    return {"text": " · ".join(t for t in titles if t), "source": url,
            "headlines": [t for t in titles if t], "feed": feed}


async def currency_rate(payload: dict | None = None) -> dict:
    """سعر صرف عملتين — open.er-api.com، بلا مفتاح."""
    payload = payload or {}
    base = str(payload.get("base") or "USD").strip().upper()
    quote = str(payload.get("quote") or "EGP").strip().upper()
    url = f"https://open.er-api.com/v6/latest/{urllib.parse.quote(base)}"
    data = await _get_json(url)
    rates = data.get("rates") or {}
    if quote not in rates:
        raise ToolFailure(f"مالقيتش سعر {base}/{quote}")
    # نفس التقريب اللي في النص، عشان الرقم اللي المستخدم بيشوفه هو الرقم
    # اللي في البيانات — من غير فرق في المنزلة الرابعة.
    rate = round(float(rates[quote]), 3)
    updated = str(data.get("time_last_update_utc", ""))[:16]
    # التحديث جزء من البيانات مش زينة في النص: عشان أي رقم في النص يبقى له أصل.
    return {"text": f"{base} = {rate:.3f} {quote} (تحديث {updated})",
            "source": url, "base": base, "quote": quote, "rate": rate,
            "updated_at": updated}
