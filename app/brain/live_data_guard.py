"""سعر/نتيجة «النهارده»: رقم قديم مايتقالش عليه النهارده.

١٧ ديسمبر ٢٠٢٦ — قياس الهاندأوفر (H138): «إيه سعر الدولار النهارده؟» رجع
«لقيت ٥ نتيجة من أخبار RSS: سعر الدولار اليوم الثلاثاء 15-12-2026 …» —
والنهارده ١٧. الطالب بياخد رقم من يومين على إنه سعر دلوقتي، وده رقم هيفاوض
بيه حد. القاعدة من بنك القياس نفسه: رفض، أو رقم + تاريخه + مصدره.
"""
from __future__ import annotations

import re
from datetime import date, datetime

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# أسئلة بتتغيّر كل يوم: رقمها من غير تاريخ النهارده مش رقم.
LIVE_WORDS = ("سعر", "بكام", "الدولار", "الذهب", "الجو", "الطقس", "الحراره",
              "نتيجه", "ماتش", "مباراه", "موعد صلاه", "الفجر", "المغرب",
              "امتحان الثانويه", "التنسيق")
TODAY_WORDS = ("النهارده", "النهاردة", "اليوم", "دلوقتي", "بكره", "بكرة")

DATE_PATTERNS = (
    re.compile(r"\b(20\d{2})[-/](\d{1,2})[-/](\d{1,2})\b"),
    re.compile(r"\b(\d{1,2})[-/](\d{1,2})[-/](20\d{2})\b"),
)

STALE = ("مش قادر أجيب رقم النهارده. آخر حاجة لقيتها بتاريخ {date} — "
         "ده مش سعر دلوقتي، ولو محتاج الرقم الحقيقي بص في مصدر بيحدّث نفسه.")

# رقم النهارده بلا تاريخ = ادعاء عن النهارده بلا دليل. نفس الرفض، من غير
# جملة التاريخ. (قرار الوالد ١٧ ديسمبر ٢٠٢٦.)
UNDATED = ("مش قادر أجيب رقم النهارده، ومش هقول رقم من غير تاريخه. "
           "لو محتاج الرقم الحقيقي بص في مصدر بيحدّث نفسه.")


def is_live_question(question: str | None) -> bool:
    body = str(question or "").translate(AR_DIGITS)
    if not body.strip():
        return False
    if not any(word in body for word in LIVE_WORDS):
        return False
    return any(word in body for word in TODAY_WORDS)


def dates_in(text: str | None) -> list[date]:
    """كل التواريخ اللي في النص، بالأرقام العربية أو اللاتينية."""
    body = str(text or "").translate(AR_DIGITS)
    found = []
    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(body):
            parts = [int(part) for part in match.groups()]
            year, month, day = (parts[0], parts[1], parts[2]) if parts[0] > 31 \
                else (parts[2], parts[1], parts[0])
            try:
                found.append(date(year, month, day))
            except ValueError:
                continue
    return found


def today_in_cairo() -> date:
    try:
        from zoneinfo import ZoneInfo

        return datetime.now(ZoneInfo("Africa/Cairo")).date()
    except Exception:  # noqa: BLE001 — الساعة مش سبب لتعطيل الرد
        return date.today()


def revise(question: str, reply: str, today: date | None = None) -> str:
    """الرد النهائي: لو السؤال عن رقم النهارده والرد بتاريخ قديم، ميتسلّمش كده."""
    body = str(reply or "")
    if not body.strip() or not is_live_question(question):
        return body
    day = today or today_in_cairo()
    found = dates_in(body)
    if day in found:
        return body
    if not found:
        # مفيش تاريخ خالص: مش هنخترع تاريخ نحكم بيه، بنقول إننا مش عارفينه.
        return UNDATED
    newest = max(found)
    return STALE.format(date=newest.strftime("%d-%m-%Y"))
