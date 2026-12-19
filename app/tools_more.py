"""أدوات حتمية ومصادر عربية مجانية بلا مفتاح — الجواب من كود أو API حقيقي.

كل أداة هنا بتشتغل بلا مفتاح ولا حساب ولا تجربة مدفوعة:

- `units.convert`: تحويل وحدات بحساب حتمي (الطول/الوزن/الحجم/الحرارة/البيانات/
  الزمن/المساحة، وفيهم الفدان المصري).
- `dates.diff`: الفرق بين تاريخين بالأيام والأسابيع، ولو التاريخ في الماضي.
- `calendar.draft`: مسودة حدث جاهزة — ملف ICS + لينك «أضف للتقويم» في جوجل.
  **مش بتنشئ حاجة في تقويمه**: هو اللي يدوس.
- `wiki.sister`: بحث في ويكاموس/ويكي مصدر/ويكي اقتباس (MediaWiki API مجاني).

قاعدة الفشل: لو الـAPI واقع، الأداة بترجّع `ok=False` وسطر عربي مفهوم. مفيش
نتيجة ملفّقة، ومفيش رقم من دماغ الموديل.
"""

from __future__ import annotations

import re

import urllib.parse
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE = "Africa/Cairo"
HTTP_TIMEOUT = 8.0


class ToolFailure(RuntimeError):
    """فشل مفهوم بيوصل للمستخدم بالعربي."""


# --- تحويل الوحدات ----------------------------------------------------------

# كل وحدة: (معامل للوحدة الأساسية، أسماء بديلة). الأساس لكل فئة أول وحدة.
_LENGTH = {
    "m": (1.0, ("متر", "مترا", "أمتار", "امتار", "meter", "metre", "m")),
    "cm": (0.01, ("سم", "سنتيمتر", "سنتيمترات", "سنتى", "cm")),
    "mm": (0.001, ("مم", "ملليمتر", "مليمتر", "mm")),
    "km": (1000.0, ("كم", "كيلومتر", "كيلومترات", "كيلو متر", "km")),
    "inch": (0.0254, ("بوصة", "بوصه", "بوصات", "انش", "إنش", "inch", "in")),
    "foot": (0.3048, ("قدم", "اقدام", "أقدام", "foot", "ft")),
    "mile": (1609.344, ("ميل", "أميال", "mile", "mi")),
    "yard": (0.9144, ("ياردة", "yard", "yd")),
}

_MASS = {
    "kg": (1.0, ("كجم", "كيلو", "كيلوجرام", "كيلو غرام", "كيلوغرام", "كيلو جرام", "kg")),
    "g": (0.001, ("جم", "جرام", "جرامات", "غرام", "g")),
    "mg": (0.000001, ("مجم", "ملليجرام", "mg")),
    "ton": (1000.0, ("طن", "أطنان", "ton", "tonne")),
    "lb": (0.45359237, ("رطل", "أرطال", "ارطال", "باوند", "pound", "lb", "lbs")),
}

_VOLUME = {
    "l": (1.0, ("لتر", "liter", "litre", "l")),
    "ml": (0.001, ("مل", "ملي", "مللي", "مليلتر", "مليلترات", "ml")),
    "cup": (0.25, ("كوب", "كوباية", "أكواب", "اكواب", "cup")),
    "gallon": (3.785411784, ("جالون", "جالونات", "gallon", "gal")),
}

_DATA = {
    "mb": (1.0, ("ميجا", "ميجابايت", "mb", "mib")),
    "kb": (0.001, ("كيلو", "كيلوبايت", "kb", "kib")),
    "gb": (1000.0, ("جيجا", "جيجابايت", "gb", "gib")),
    "byte": (0.000001, ("بايت", "byte", "b")),
}

_TIME = {
    "hour": (1.0, ("ساعة", "ساعه", "ساعات", "ساعتين", "hour", "hours", "h")),
    "minute": (1 / 60, ("دقيقة", "دقيقه", "دقائق", "دقايق", "minute", "minutes", "min")),
    "second": (1 / 3600, ("ثانية", "ثانيه", "ثواني", "ثوان", "second", "seconds", "sec", "s")),
    "day": (24.0, ("يوم", "أيام", "ايام", "day", "d")),
    "week": (168.0, ("أسبوع", "اسبوع", "أسابيع", "اسابيع", "week", "weeks", "w")),
}

_AREA = {
    "m2": (1.0, ("متر مربع", "م2", "m2", "sqm")),
    "km2": (1_000_000.0, ("كيلومتر مربع", "كم2", "km2")),
    "feddan": (4200.833, ("فدان", "أفدنة", "فدادين", "feddan")),
    "acre": (4046.8564224, ("فدان إنجليزي", "acre")),
    "hectare": (10_000.0, ("هكتار", "hectare", "ha")),
}

_TEMPERATURE = {"c": (1.0, ("سليزيوس", "مئوية", "c", "celsius")),
                "f": (1.0, ("فهرنهايت", "f", "fahrenheit")),
                "k": (1.0, ("كلفن", "kelvin", "k"))}

_CATEGORIES: dict[str, dict[str, tuple[float, tuple[str, ...]]]] = {
    "length": _LENGTH, "mass": _MASS, "volume": _VOLUME, "data": _DATA,
    "time": _TIME, "area": _AREA, "temperature": _TEMPERATURE,
}

_ALIASES: dict[str, tuple[str, str]] = {}
for _category, _units in _CATEGORIES.items():
    for _unit, (_factor, _names) in _units.items():
        for _name in _names:
            _ALIASES[_name.strip().lower()] = (_category, _unit)
        _ALIASES[_unit.lower()] = (_category, _unit)


# «كيلو» و«ميجا» و«م» ليها أكتر من معنى، والغلط إن آخر جدول بياخدها:
# «حوّل ٥ كيلو لجرام» كان بيقول كيلوبايت ومش من نفس النوع (١٧ ديسمبر ٢٠٢٦).
# المعنى الغالب في كلامه هو اللي بيفوز.
_OVERRIDES = {"كيلو": ("mass", "kg"), "م": ("length", "m"), "كم": ("length", "km"),
              "ميجا": ("data", "mb"), "جيجا": ("data", "gb"), "جرام": ("mass", "g")}
_ALIASES.update(_OVERRIDES)
# الكلمة اللي ليها أكتر من معنى، والمعنى بيتحدد من الوحدة التانية:
# «١٠ جيجا إلى كيلو» الكيلو هنا كيلوبايت، و«٥ كيلو لجرام» كيلوجرام.
_AMBIGUOUS = {"كيلو": (("mass", "kg"), ("data", "kb"), ("length", "km")),
              "م": (("length", "m"), ("time", "minute")),
              "جرام": (("mass", "g"),)}


def resolve_unit(name: str, prefer: str | None = None) -> tuple[str, str]:
    """اسم الوحدة (عربي أو إنجليزي) → (الفئة، الوحدة القياسية)."""
    key = " ".join(str(name or "").split()).strip().lower()
    # «درجة مئوية» و«درجة فهرنهايت»: «درجة» مش جزء من اسم الوحدة، و«لـقدم»
    # فيها تطويل مش جزء من الاسم (١٧ ديسمبر ٢٠٢٦).
    key = re.sub(r"^(?:درجة|درجه)\s+", "", key).replace("\u0640", "").strip()
    options = _AMBIGUOUS.get(key)
    if options:
        if prefer:
            for category, unit in options:
                if category == prefer:
                    return category, unit
        return options[0]
    found = _ALIASES.get(key)
    if found is None:
        raise ToolFailure(f"الوحدة «{name}» مش معروفة عندي.")
    return found


def _temperature(value: float, source: str, target: str) -> float:
    celsius = {"c": value,
               "f": (value - 32) * 5 / 9,
               "k": value - 273.15}[source]
    return {"c": celsius,
            "f": celsius * 9 / 5 + 32,
            "k": celsius + 273.15}[target]


def convert_units(value: float, source: str, target: str) -> tuple[float, str]:
    """القيمة بالوحدة المطلوبة + سطر عربي بالنتيجة."""
    source_category, source_unit = resolve_unit(source)
    target_category, target_unit = resolve_unit(target, prefer=source_category)
    if source_category != target_category:
        source_category, source_unit = resolve_unit(source, prefer=target_category)
    if source_category != target_category:
        raise ToolFailure(
            f"«{source}» و«{target}» مش من نفس النوع، فمفيش تحويل بينهم.")
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ToolFailure("محتاج رقم صحيح للتحويل.") from error
    if source_category == "temperature":
        result = _temperature(number, source_unit, target_unit)
    else:
        result = number * _CATEGORIES[source_category][source_unit][0] \
            / _CATEGORIES[source_category][target_unit][0]
    shown = round(result, 6)
    if shown == int(shown):
        shown = int(shown)
    return float(result), f"{number:g} {source} = {shown} {target}"


# --- فرق التواريخ -----------------------------------------------------------

_ARABIC_DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")


def parse_date(text: str, *, timezone_name: str = DEFAULT_TIMEZONE) -> date:
    """تاريخ YYYY-MM-DD أو DD/MM/YYYY أو «النهاردة»/«بكرة»/«امبارح»."""
    raw = " ".join(str(text or "").split()).strip()
    lowered = raw.lower()
    today = datetime.now(ZoneInfo(timezone_name)).date()
    if lowered in {"today", "النهاردة", "النهارده", "اليوم"}:
        return today
    if lowered in {"tomorrow", "بكرة", "بكره", "غدا", "غدًا"}:
        return today + timedelta(days=1)
    if lowered in {"yesterday", "امبارح", "أمس"}:
        return today - timedelta(days=1)
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw, pattern).date()
        except ValueError:
            continue
    raise ToolFailure(f"التاريخ «{text}» مش مفهوم — اكتبه 2026-12-31 مثلًا.")


def date_diff(start: date, end: date) -> dict:
    days = (end - start).days
    weeks, rest = divmod(abs(days), 7)
    direction = "بعد" if days > 0 else ("قبل" if days < 0 else "نفس اليوم")
    line = f"{abs(days)} يوم {direction} ({weeks} أسبوع و{rest} يوم)."
    return {"days": days, "weeks": weeks, "remainder_days": rest,
            "weekday_start": _ARABIC_DAYS[start.weekday()],
            "weekday_end": _ARABIC_DAYS[end.weekday()], "text": line}


# --- مسودة حدث في التقويم ---------------------------------------------------

def _ics_time(moment: datetime, zone: ZoneInfo) -> str:
    return moment.astimezone(zone).strftime("%Y%m%dT%H%M%S")


def event_draft(*, title: str, day: str, start: str, minutes: int = 60,
                location: str = "", description: str = "",
                timezone_name: str = DEFAULT_TIMEZONE) -> dict:
    """مسودة حدث: ملف ICS + لينك «أضف للتقويم». **مفيش كتابة في تقويمه.**"""
    zone = ZoneInfo(timezone_name)
    when = parse_date(day, timezone_name=timezone_name)
    try:
        hour, minute = [int(part) for part in str(start).replace(".", ":").split(":")[:2]]
    except (TypeError, ValueError) as error:
        raise ToolFailure("وقت البداية مش مفهوم — اكتبه 18:30 مثلًا.") from error
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ToolFailure("وقت البداية لازم يكون بين 00:00 و23:59.")
    begin = datetime(when.year, when.month, when.day, hour, minute, tzinfo=zone)
    finish = begin + timedelta(minutes=max(15, int(minutes or 60)))

    stamp = datetime.now(zone).strftime("%Y%m%dT%H%M%SZ")
    ics = "\r\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//KEMET//assistant//AR",
        "BEGIN:VEVENT",
        f"UID:kemet-{stamp}-{begin.strftime('%Y%m%dT%H%M')}@kemet",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{_ics_time(begin, zone)}",
        f"DTEND:{_ics_time(finish, zone)}",
        f"SUMMARY:{title.strip()}",
        f"LOCATION:{location.strip()}",
        f"DESCRIPTION:{description.strip()}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ])
    query = urllib.parse.urlencode({
        "action": "TEMPLATE",
        "text": title.strip(),
        "dates": f"{_ics_time(begin, zone)}/{_ics_time(finish, zone)}",
        "ctz": timezone_name,
        "location": location.strip(),
        "details": description.strip(),
    })
    link = "https://calendar.google.com/calendar/render?" + query
    human = (f"{_ARABIC_DAYS[when.weekday()]} {when.strftime('%Y-%m-%d')} "
             f"من {begin.strftime('%H:%M')} لـ{finish.strftime('%H:%M')}")
    return {
        "ok": True,
        "title": title.strip(),
        "when": human,
        "ics": ics,
        "google_link": link,
        "text": (f"مسودة: {title.strip()} — {human}. "
                 "افتح اللينك تضيفها لتقويمك، أو خد ملف ICS. "
                 "مش هضيفها في تقويمك من نفسي."),
        "needs_approval": True,
    }


# --- ويكاموس/ويكي مصدر/ويكي اقتباس ------------------------------------------

_SISTER_HOSTS = {
    "wiktionary": "ar.wiktionary.org",
    "wikiquote": "ar.wikiquote.org",
    "wikisource": "ar.wikisource.org",
}
_SISTER_LABELS = {"wiktionary": "ويكاموس", "wikiquote": "ويكي اقتباس",
                  "wikisource": "ويكي مصدر"}


async def sister_search(site: str, query: str, *, limit: int = 3,
                        client: Any = None) -> dict:
    """بحث في ويكي تابعة (مجاني، MediaWiki API، بلا مفتاح)."""
    host = _SISTER_HOSTS.get(str(site or "").strip().lower())
    if host is None:
        raise ToolFailure("المصدر لازم يكون wiktionary أو wikiquote أو wikisource.")
    text = " ".join(str(query or "").split())
    if not text:
        raise ToolFailure("محتاج كلمة أو جملة أدوّر بيها.")
    import httpx

    owned = client is None
    client = client or httpx.AsyncClient(timeout=HTTP_TIMEOUT)
    params = {"action": "query", "list": "search", "srsearch": text,
              "format": "json", "srlimit": str(max(1, min(int(limit), 5)))}
    try:
        response = await client.get(f"https://{host}/w/api.php", params=params,
                                    headers={"user-agent": "KEMET/1.0"})
        if response.status_code != 200:
            raise ToolFailure(f"{_SISTER_LABELS[site]} رجّع {response.status_code}.")
        data = response.json()
    except ToolFailure:
        raise
    except Exception as error:  # noqa: BLE001 — شبكة واقعة: سطر مفهوم
        raise ToolFailure(f"مش قادر أوصل {_SISTER_LABELS[site]} دلوقتي.") from error
    finally:
        if owned:
            await client.aclose()

    rows = ((data or {}).get("query") or {}).get("search") or []
    results = []
    for row in rows:
        title = str(row.get("title") or "")
        snippet = str(row.get("snippet") or "")
        snippet = " ".join(snippet.replace("<span class=\"searchmatch\">", "")
                           .replace("</span>", "").split())
        results.append({"title": title, "snippet": snippet[:220],
                        "url": f"https://{host}/wiki/" + urllib.parse.quote(title.replace(" ", "_"))})
    if not results:
        return {"ok": False, "results": [],
                "text": f"مالقيتش «{text}» في {_SISTER_LABELS[site]}."}
    lines = [f"- {item['title']}: {item['snippet']}\n  {item['url']}" for item in results]
    return {"ok": True, "results": results,
            "source": _SISTER_LABELS[site],
            "text": f"من {_SISTER_LABELS[site]}:\n" + "\n".join(lines)}
