"""جوجل في كيميت — قراءة الأول، ومجاني بالكامل.

الطريق المجاني اللي مش محتاج مفتاح API ولا OAuth ولا حساب مطوّر:

- **التقويم**: جوجل بيدي لكل تقويم «عنوان سري بصيغة iCal» (Secret address in
  iCal format). اللينك ده بيقرا التقويم من غير أي مصادقة تفاعلية، فبنقراه
  بـhttpx ونفكّ الـICS هنا. مفيش مفتاح يتسرب، ومفيش موافقة على شاشة جوجل.
- **الجيميل**: IMAP على `imap.gmail.com` بكلمة سر تطبيق (App Password) بعد
  تشغيل التحقق بخطوتين. ده بروتوكول قراءة قياسي، مش API مدفوع، وبيشتغل من
  أي استضافة.

قاعدتان في الملف ده:

1. **قراءة بس.** الاتصال بالـIMAP بيفتح INBOX بـ`readonly=True`، ومفيش أي
   أمر بيغيّر حالة رسالة (مفيش STORE ولا APPEND ولا COPY ولا EXPUNGE). ده
   مش تفضيل أسلوبي: صندوق أحمد مش مكان نعدّل فيه من غير أمره.
2. **الكتابة (إنشاء موعد/إرسال ميل) متقفلة في الكود.** `WRITE_ENABLED=False`
   و`event_draft()` بترجّع مسودة للمراجعة بس، مش بتنفّذ. الكتابة في تقويم
   أحمد محتاجة موافقته، وده سؤال بيتسجّل في التقرير مش قرار بيتاخد لوحده.
"""

from __future__ import annotations

import asyncio
import imaplib
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from email import message_from_bytes
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE = "Africa/Cairo"
MAX_EVENTS = 30
MAX_MESSAGES = 10
MAX_BODY_CHARS = 400

# الكتابة في التقويم/الميل متقفلة لحد ما صاحب الحساب يوافق على النطاق.
WRITE_ENABLED = False
WRITE_BLOCKED = ("الكتابة في تقويمك أو إرسال ميل من حسابك محتاجة موافقتك الأول — "
                 "مش هعملها من نفسي.")


class GoogleReadError(RuntimeError):
    """فشل مفهوم: الرسالة دي بتتحول لعربي في `tool_runner`."""


@dataclass
class Event:
    summary: str
    start: datetime
    end: datetime | None = None
    all_day: bool = False
    location: str = ""
    description: str = ""
    uid: str = ""

    def line(self, zone: ZoneInfo) -> str:
        local = self.start.astimezone(zone)
        if self.all_day:
            when = local.strftime("%Y-%m-%d") + " (يوم كامل)"
        else:
            when = local.strftime("%Y-%m-%d %H:%M")
            if self.end is not None:
                when += "–" + self.end.astimezone(zone).strftime("%H:%M")
        place = f" — {self.location}" if self.location else ""
        return f"{when}: {self.summary}{place}"


# --- التقويم: ICS -----------------------------------------------------------


def _unfold(text: str) -> list[str]:
    """الـICS بيلفّ السطر الطويل بسطر بيبدأ بمسافة — بنفرده قبل التحليل."""
    lines: list[str] = []
    for raw in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw.startswith((" ", "\t")) and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return lines


def _unescape(value: str) -> str:
    return (value.replace("\\n", "\n").replace("\\N", "\n")
            .replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\"))


def _split_property(line: str) -> tuple[str, dict[str, str], str]:
    """`DTSTART;TZID=Africa/Cairo:20261217T090000` → (اسم، بارامترات، قيمة)."""
    if ":" not in line:
        return "", {}, ""
    head, value = line.split(":", 1)
    parts = head.split(";")
    name = parts[0].strip().upper()
    params: dict[str, str] = {}
    for item in parts[1:]:
        if "=" in item:
            key, raw = item.split("=", 1)
            params[key.strip().upper()] = raw.strip().strip('"')
    return name, params, value.strip()


def _parse_dt(value: str, params: dict[str, str],
              default_zone: ZoneInfo) -> tuple[datetime, bool]:
    """قيمة تاريخ ICS → (وقت، يوم كامل؟)."""
    raw = (value or "").strip()
    all_day = params.get("VALUE", "").upper() == "DATE" or (
        len(raw) == 8 and raw.isdigit())
    try:
        if all_day:
            return datetime.strptime(raw[:8], "%Y%m%d").replace(
                tzinfo=default_zone), True
        if raw.endswith("Z"):
            return datetime.strptime(raw, "%Y%m%dT%H%M%SZ").replace(
                tzinfo=timezone.utc), False
        zone = default_zone
        tzid = params.get("TZID")
        if tzid:
            try:
                zone = ZoneInfo(tzid)
            except Exception:  # noqa: BLE001 — منطقة مش معروفة: توقيت المستخدم
                zone = default_zone
        return datetime.strptime(raw, "%Y%m%dT%H%M%S").replace(tzinfo=zone), False
    except ValueError as error:
        raise GoogleReadError(f"تاريخ في التقويم مش مفهوم: {raw}") from error


def parse_ics(text: str, *, timezone_name: str = DEFAULT_TIMEZONE,
              limit: int = MAX_EVENTS) -> list[Event]:
    """أحداث التقويم من نص ICS، مرتّبة بالبداية."""
    zone = ZoneInfo(timezone_name)
    events: list[Event] = []
    current: dict[str, Any] | None = None
    for line in _unfold(text):
        upper = line.strip().upper()
        if upper == "BEGIN:VEVENT":
            current = {}
            continue
        if upper == "END:VEVENT":
            if current is not None:
                event = _event_from(current, zone)
                if event is not None:
                    events.append(event)
            current = None
            continue
        if current is None or not line.strip():
            continue
        name, params, value = _split_property(line)
        if not name:
            continue
        current[name] = (value, params)
    events.sort(key=lambda item: item.start)
    return events[:limit]


def _event_from(fields: dict[str, Any], zone: ZoneInfo) -> Event | None:
    start_raw = fields.get("DTSTART")
    if not start_raw:
        return None
    start, all_day = _parse_dt(start_raw[0], start_raw[1], zone)
    end: datetime | None = None
    if "DTEND" in fields:
        try:
            end, _ = _parse_dt(fields["DTEND"][0], fields["DTEND"][1], zone)
        except GoogleReadError:
            end = None
    summary = _unescape(fields.get("SUMMARY", ("", {}))[0]) or "(بدون عنوان)"
    location = _unescape(fields.get("LOCATION", ("", {}))[0])
    description = _unescape(fields.get("DESCRIPTION", ("", {}))[0])
    return Event(summary=summary.strip(), start=start, end=end, all_day=all_day,
                 location=location.strip(),
                 description=description.strip()[:MAX_BODY_CHARS],
                 uid=fields.get("UID", ("", {}))[0])


async def fetch_ics(url: str, *, client: Any = None, timeout: float = 15.0) -> str:
    """نص التقويم من اللينك السري. مفيش مفتاح: اللينك نفسه هو الصلاحية."""
    import httpx

    if not url:
        raise GoogleReadError("مفيش تقويم مربوط — محتاج لينك ICS السري من إعدادات جوجل.")
    owned = client is None
    client = client or httpx.AsyncClient(timeout=timeout, follow_redirects=True)
    try:
        response = await client.get(url, headers={"accept": "text/calendar,*/*"})
        if response.status_code != 200:
            raise GoogleReadError(
                f"التقويم رجّع {response.status_code} — اللينك غالبًا اتغيّر أو اتقفل.")
        return response.text
    except GoogleReadError:
        raise
    except Exception as error:  # noqa: BLE001 — شبكة واقعة: رسالة مفهومة
        raise GoogleReadError(f"مش قادر أوصل للتقويم ({type(error).__name__}).") from error
    finally:
        if owned:
            await client.aclose()


async def calendar_events(*, days: int = 7, now: datetime | None = None,
                          url: str | None = None, client: Any = None,
                          timezone_name: str = DEFAULT_TIMEZONE) -> list[Event]:
    """أحداث النافذة الجاية (من أول النهاردة لـ`days` يوم)."""
    zone = ZoneInfo(timezone_name)
    moment = (now or datetime.now(zone)).astimezone(zone)
    start = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=max(1, int(days)))
    if url is None:
        from app.config import settings

        url = getattr(settings, "calendar_ics_url", "") or ""
    events = parse_ics(await fetch_ics(url, client=client),
                       timezone_name=timezone_name)
    return [event for event in events
            if start <= event.start.astimezone(zone) < end]


def events_text(events: list[Event], *, timezone_name: str = DEFAULT_TIMEZONE) -> str:
    if not events:
        return "مفيش أحداث في التقويم في الفترة دي."
    zone = ZoneInfo(timezone_name)
    return "\n".join(f"- {event.line(zone)}" for event in events)


# --- الجيميل: IMAP قراءة بس ------------------------------------------------


def _header(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:  # noqa: BLE001 — ترويسة مشفّرة بايظة
        return str(value)


def _body_snippet(message) -> str:
    """أول نص مقروء في الرسالة، من غير مرفقات ومن غير HTML خام."""
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                payload = part.get_payload(decode=True) or b""
                charset = part.get_content_charset() or "utf-8"
                return " ".join(payload.decode(charset, "replace").split())
        return ""
    payload = message.get_payload(decode=True) or b""
    charset = message.get_content_charset() or "utf-8"
    text = payload.decode(charset, "replace")
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(text.split())


def parse_message(raw: bytes) -> dict:
    """رسالة IMAP خام → حقول نستخدمها في الرد."""
    message = message_from_bytes(raw)
    sent = ""
    if message.get("Date"):
        try:
            sent = parsedate_to_datetime(message["Date"]).isoformat()
        except Exception:  # noqa: BLE001
            sent = str(message["Date"])
    return {
        "subject": _header(message.get("Subject")) or "(بدون موضوع)",
        "from": _header(message.get("From")),
        "date": sent,
        "snippet": _body_snippet(message)[:MAX_BODY_CHARS],
    }


class InboxConfig:
    def __init__(self, user: str, password: str, host: str = "imap.gmail.com"):
        self.user = user
        self.password = password
        self.host = host

    def __repr__(self) -> str:                 # ممنوع كلمة السر في أي لوج
        return f"InboxConfig(user={self.user!r}, host={self.host!r})"


def inbox_config() -> InboxConfig | None:
    from app.config import settings

    user = getattr(settings, "gmail_imap_user", "") or ""
    password = getattr(settings, "gmail_imap_password", "") or ""
    if not user or not password:
        return None
    host = getattr(settings, "gmail_imap_host", "") or "imap.gmail.com"
    return InboxConfig(user=user, password=password, host=host)


def _read_inbox(config: InboxConfig, query: str, limit: int,
                connection: Any = None) -> list[dict]:
    """قراءة متزامنة (بتتنفّذ في ثريد). `readonly=True` مقصودة."""
    own = connection is None
    conn = connection
    if own:
        conn = imaplib.IMAP4_SSL(config.host)
        conn.login(config.user, config.password)
    try:
        conn.select("INBOX", readonly=True)
        criteria = query.strip() or "ALL"
        status, data = conn.search(None, criteria)
        if status != "OK":
            raise GoogleReadError("مش قادر أدوّر في صندوق الوارد دلوقتي.")
        ids = (data[0] or b"").split()
        picked = ids[-max(1, int(limit)):][::-1]
        messages: list[dict] = []
        for message_id in picked:
            status, payload = conn.fetch(message_id, "(RFC822)")
            if status != "OK" or not payload:
                continue
            raw = b""
            for part in payload:
                if isinstance(part, tuple) and len(part) == 2:
                    raw = part[1]
                    break
            if raw:
                messages.append(parse_message(raw))
        return messages
    finally:
        if own:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
            conn.logout()


async def inbox_search(query: str = "", limit: int = MAX_MESSAGES, *,
                       config: InboxConfig | None = None,
                       connection: Any = None) -> list[dict]:
    """آخر الرسائل المطابقة — قراءة بس، من غير أي تعديل على الصندوق."""
    cfg = config or inbox_config()
    if cfg is None:
        raise GoogleReadError("مفيش جيميل مربوط — محتاج كلمة سر تطبيق من إعدادات جوجل.")
    return await asyncio.to_thread(_read_inbox, cfg, query, limit, connection)


def messages_text(messages: list[dict]) -> str:
    if not messages:
        return "مفيش رسائل مطابقة في صندوق الوارد."
    lines = []
    for item in messages:
        head = f"- {item.get('subject', '')}"
        if item.get("from"):
            head += f" (من {item['from']})"
        if item.get("date"):
            head += f" — {item['date'][:16]}"
        snippet = item.get("snippet") or ""
        if snippet:
            head += f"\n  {snippet}"
        lines.append(head)
    return "\n".join(lines)


# --- الكتابة: مسودة بس، مفيش تنفيذ -----------------------------------------


def event_draft(summary: str, start: datetime, end: datetime | None = None,
                *, location: str = "", description: str = "") -> dict:
    """مسودة موعد للمراجعة. **مش بتنشئ حاجة** — الكتابة متقفلة."""
    return {
        "kind": "calendar_event_draft",
        "summary": summary.strip(),
        "start": start.isoformat(),
        "end": end.isoformat() if end else "",
        "location": location.strip(),
        "description": description.strip(),
        "needs_approval": True,
        "blocked_reason": WRITE_BLOCKED if not WRITE_ENABLED else "",
    }


def write_enabled() -> bool:
    return WRITE_ENABLED


def configured() -> dict[str, bool]:
    from app.config import settings

    return {
        "calendar": bool(getattr(settings, "calendar_ics_url", "")),
        "gmail": bool(getattr(settings, "gmail_imap_user", "")
                      and getattr(settings, "gmail_imap_password", "")),
        "write": WRITE_ENABLED,
    }
