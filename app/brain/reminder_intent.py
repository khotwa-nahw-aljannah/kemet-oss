"""طلب تذكير من كلام عادي: «فكرني بعد ساعة أتصل بأمي».

١٨ ديسمبر ٢٠٢٦ — قرار أحمد: كيميت مش بوت مذاكرة، ولازم يبقى مساعد في كل
حاجة. قياس حي على `a63bf6a`: «فكرني بعد ساعة أتصل بأمي» رجع «مفيش مصدر
موثوق للسؤال ده» لأن مفيش حد بيفهم إن ده طلب تذكير.

الوحدة دي قراءة/فهم بس: بتحوّل الكلام لوقت ونص تذكير. الإنشاء نفسه في
`ReminderRepository` ومحتاج قناة الشخص (اللي سأل منها).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.reminders import DEFAULT_TIMEZONE

TRIGGERS = ("فكرني", "فكرنى", "ذكرني", "ذكرنى", "افتكرني", "نبهني", "نبّهني",
            "ماتنسانيش", "متنسانيش")

# «بعد ١٠ دقايق»، «بعد ساعتين»، «بعد نص ساعة»، «بعد ربع ساعة»
RELATIVE = re.compile(
    r"بعد\s+(نص|نصف|ربع)?\s*"
    r"(?:(\d+|[٠-٩]+)\s*)?"
    r"(دقيقه|دقيقة|دقايق|دقائق|دقيقتين|ساعه|ساعة|ساعات|ساعتين|يوم|يومين|ايام|أيام|اسبوع|أسبوع|اسابيع)",
)

UNIT_MINUTES = {
    "دقيقه": 1, "دقيقة": 1, "دقايق": 1, "دقائق": 1, "دقيقتين": 2,
    "ساعه": 60, "ساعة": 60, "ساعات": 60, "ساعتين": 120,
    "يوم": 1440, "يومين": 2880, "ايام": 1440, "أيام": 1440,
    "اسبوع": 10080, "أسبوع": 10080, "اسابيع": 10080,
}

# «الساعة ٥»، «الساعه ٥:٣٠»، «الساعة ٥ ونص»
CLOCK = re.compile(
    r"(?:الساعه|الساعة)\s*(\d{1,2}|[٠-٩]{1,2})(?:\s*[:٫]\s*(\d{1,2}|[٠-٩]{1,2}))?",
)
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
HALF_PAST = ("ونص", "و نص")
TOMORROW = ("بكره", "بكرة", "غدا", "غدًا")


def _num(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(str(value).translate(ARABIC_DIGITS))
    except ValueError:
        return None


def _strip_trigger(text: str) -> str:
    body = str(text or "").strip()
    for trigger in TRIGGERS:
        idx = body.find(trigger)
        if idx >= 0:
            return (body[:idx] + " " + body[idx + len(trigger):]).strip()
    return body


def _clean_what(body: str, spans: list[tuple[int, int]]) -> str:
    out = body
    for start, end in sorted(spans, reverse=True):
        out = out[:start] + " " + out[end:]
    out = re.sub(r"\s+", " ", out).strip(" ،,.؟!")
    return out


def parse(text: str, now: datetime | None = None) -> dict | None:
    """طلب تذكير؟ بيرجّع dict، أو None لو الكلام مش طلب تذكير.

    {"when": datetime|None, "needs_time": bool, "what": str}
    """
    body = str(text or "").strip()
    if not body or not any(trigger in body for trigger in TRIGGERS):
        return None
    zone = ZoneInfo(DEFAULT_TIMEZONE)
    if now is None:
        now = datetime.now(zone)
    elif now.tzinfo is not None:
        now = now.astimezone(zone)
    rest = _strip_trigger(body)
    spans: list[tuple[int, int]] = []
    when: datetime | None = None

    rel = RELATIVE.search(rest)
    if rel:
        spans.append(rel.span())
        frac, number, unit = rel.group(1), _num(rel.group(2)), rel.group(3)
        count = number or 1
        minutes = UNIT_MINUTES.get(unit, 1) * count
        if frac in ("نص", "نصف"):
            minutes = max(1, minutes // 2)
        elif frac == "ربع":
            minutes = max(1, minutes // 4)
        when = now + timedelta(minutes=minutes)

    if when is None:
        clock = CLOCK.search(rest)
        if clock:
            spans.append(clock.span())
            hour = _num(clock.group(1)) or 0
            minute = _num(clock.group(2)) or 0
            if any(mark in rest for mark in HALF_PAST):
                minute = 30
            # «م» لوحدها كلمة (٥ م)، مش حرف جوّه كلمة: «أروح الجيم» فيها م
            # وكانت بتخلي الساعة ٧ تبقى ٧ بالليل. (١٨ ديسمبر ٢٠٢٦)
            afternoon = bool(re.search(r"(?:^|\s)م(?:\s|$)", rest)) or any(
                mark in rest for mark in ("بعد الضهر", "بعد الظهر", "مساءً", "مساء",
                                          "بالليل", "بليل"))
            if afternoon and hour < 12:
                hour += 12
            candidate = now.replace(hour=hour % 24, minute=minute, second=0, microsecond=0)
            _tomorrow = next((mark for mark in TOMORROW if mark in rest), "")
            if _tomorrow:
                _start = rest.find(_tomorrow)
                spans.append((_start, _start + len(_tomorrow)))
                candidate = candidate + timedelta(days=1)
            elif candidate <= now:
                # «فكرني الساعة ٥» الساعة ١ الضهر: المعنى الغالب ٥ العصر
                # مش ٥ الفجر بكره. بناخد اللي بعده في نفس اليوم الأول.
                later = candidate + timedelta(hours=12)
                candidate = later if hour < 12 and later > now else candidate + timedelta(days=1)
            when = candidate
            # علامات بعد الضهر بتتشال من نص التذكير كمان («٥ م» مش تذكير بـ«م»).
            for mark in ("بعد الضهر", "بعد الظهر", "مساءً", "مساء", "بالليل", "بليل"):
                _at = rest.find(mark)
                if _at >= 0:
                    spans.append((_at, _at + len(mark)))
            _standalone = re.search(r"(?:^|\s)(م)(?:\s|$)", rest)
            if _standalone:
                spans.append(_standalone.span(1))
        elif any(mark in rest for mark in TOMORROW):
            spans.append((rest.find(TOMORROW[0]) if TOMORROW[0] in rest else 0, len(rest)))
            when = now.replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=1)

    what = _clean_what(rest, spans)
    return {"when": when, "needs_time": when is None, "what": what}


def confirm_text(parsed: dict, timezone_label: str = "") -> str:
    """تأكيد قصير بالوقت المحلي — أو سؤال وقت واحد لو الوقت مش مفهوم."""
    what = (parsed.get("what") or "").strip()
    when = parsed.get("when")
    if parsed.get("needs_time") or when is None:
        suffix = f" على «{what}»" if what else ""
        return f"تمام، هفكّرك{suffix} — بس قولي الساعة كام أو بعد قد إيه."
    stamp = when.strftime("%H:%M")
    day = when.strftime("%d/%m")
    label = ""
    if timezone_label:
        label = (" بتوقيت القاهرة" if timezone_label == "Africa/Cairo"
                 else f" ({timezone_label})")
    suffix = f": {what}" if what else ""
    return f"تمام، فاكرك {day} الساعة {stamp}{label}{suffix}."


CHANNEL_NAMES = {"telegram": "تليجرام", "whatsapp": "واتساب", "sms": "رسالة",
                 "app": "هنا في التطبيق"}


async def _recipient_rows(session, owner_id):
    """قنوات الشخص، ولو مفيش ولا قناة بنعمل قناة التطبيق نفسها.

    ١٨ ديسمبر ٢٠٢٦ — قرار صاحب الحساب: «التذكير مايترفضش عشان مفيش قناة
    خارجية مربوطة». التطبيق قناة، والقيد اللي كان بيمنعها اتشال في
    migration 0364 (connector_account_id بيقبل NULL لما provider='app').
    """
    from sqlalchemy import text as _sql

    from app.config import settings
    from app.unified import digits

    params = {"owner_id": owner_id,
              "telegram": str(settings.auto_reply_chat_id or "").strip(),
              "whatsapp": digits(settings.auto_reply_whatsapp_number)}
    select = _sql(
        """
        SELECT r.id, r.provider, r.provider_recipient_id, r.display_name,
               r.connector_account_id
        FROM public.kemet_trusted_recipients r
        LEFT JOIN public.kemet_connector_accounts a ON a.id = r.connector_account_id
        WHERE r.owner_id = :owner_id AND r.revoked_at IS NULL
          AND r.verified_at IS NOT NULL
          AND (r.provider = 'app' OR (r.person_id = r.owner_id AND a.status = 'active' AND (
            (r.provider = 'telegram' AND :telegram <> '' AND r.provider_recipient_id = :telegram)
            OR (r.provider = 'whatsapp' AND :whatsapp <> '' AND
                regexp_replace(r.provider_recipient_id, '[^0-9]', '', 'g') = :whatsapp)
          )))
        ORDER BY CASE r.provider WHEN 'telegram' THEN 0 WHEN 'whatsapp' THEN 1 ELSE 2 END,
                 r.created_at DESC
        """)
    rows = (await session.execute(select, params)).mappings().all()
    if rows:
        return rows
    # The external recipient unique key includes the connector id; NULL app
    # rows would not conflict. Serialize first use by the same owner.
    await session.execute(_sql("SELECT id FROM public.kemet_users WHERE id = :owner_id FOR UPDATE"), params)
    rows = (await session.execute(select, params)).mappings().all()
    if rows:
        return rows
    created = (await session.execute(_sql(
        """
        INSERT INTO public.kemet_trusted_recipients
            (owner_id, connector_account_id, provider, provider_recipient_id,
             display_name, verified_at)
        VALUES (:owner_id, NULL, 'app', :handle, 'التطبيق', now())
        ON CONFLICT DO NOTHING
        RETURNING id, provider, provider_recipient_id, display_name, connector_account_id
        """),
        {"owner_id": owner_id, "handle": str(owner_id)},
    )).mappings().all()
    if created:
        return created
    return (await session.execute(select, params)).mappings().all()


async def handle(session, owner_id, text: str, now: datetime | None = None,
                 *, app_conversation_id=None, commit: bool = True) -> str | None:
    """طلب تذكير → ينشئه ويرجّع تأكيد. مش طلب تذكير → None.

    القناة: اللي الشخص بيستخدمها. في شات التطبيق مفيش قناة دفع، فبنستخدم
    آخر قناة مربوطة بحسابه (تليجرام الأول زي باقي الكود)، والتأكيد بيقول
    القناة صراحةً عشان محدش يتفاجئ.
    """
    parsed = parse(text, now=now)
    if parsed is None:
        return None
    if parsed.get("needs_time"):
        return confirm_text(parsed)

    from app.reminders import ReminderRepository

    rows = await _recipient_rows(session, owner_id)
    if not rows:
        return "مش قادر أحفظ التذكير دلوقتي — جرّب تاني بعد شوية."
    row = rows[0]
    anchor = parsed["when"]
    try:
        await ReminderRepository(session).create(
            owner_id=owner_id,
            recipient=dict(row),
            message=(parsed.get("what") or "تذكير"),
            anchor_local=anchor,
            kind="once",
            timezone_name=DEFAULT_TIMEZONE,
            app_conversation_id=app_conversation_id,
        )
        if commit:
            await session.commit()
    except Exception:  # noqa: BLE001 — التذكير مايكسرش الشات
        try:
            await session.rollback()
        except Exception:  # noqa: BLE001
            pass
        return "مش قادر أحفظ التذكير دلوقتي — جرّب تاني بعد شوية."
    provider = str(row["provider"])
    channel = CHANNEL_NAMES.get(provider, provider)
    destination = channel if provider == "app" else f"على {channel}"
    return confirm_text(parsed, timezone_label=DEFAULT_TIMEZONE) + f" هيوصلك {destination}."
