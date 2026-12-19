"""فحوصات كائنات الخدمات: روابط التنزيل، التصدير المتعدد، تكرار المعرفات،
صيغ التواريخ، أحداث اليوم الكامل وحدودها وتكرارها، اختيار التقويم، الدعوات والحضور،
رابط الاجتماع، مساحة العمل، القناة الخاصة، وإشعارات الرسائل.

بنود دفعة ٨: ٩٩٧–١٠١٠.
"""
from __future__ import annotations

from datetime import datetime, timedelta

# ---------------------------------------------------------------- ٩٩٧–٩٩٩ الملفات

def download_link(expires_at: str, now: str) -> dict:
    """رابط مؤقت ليه صلاحية، ومبيتحفظش كرابط دائم (البند ٩٩٧)."""
    try:
        expires = datetime.fromisoformat(str(expires_at))
        current = datetime.fromisoformat(str(now))
    except (ValueError, TypeError):
        return {"ok": False, "verdict": "صلاحية الرابط غير معروفة — محتاج رابط جديد"}
    if current >= expires:
        return {"ok": False, "expired": True,
                "verdict": "الرابط انتهت صلاحيته — محتاج رابط جديد قبل التنزيل"}
    left = (expires - current).total_seconds() / 60
    return {"ok": True, "expired": False, "minutes_left": round(left),
            "verdict": f"الرابط صالح {left:.0f} دقيقة — مؤقت مش دائم"}


def multi_export(results) -> dict:
    """تصدير مجموعة: كل ملف ليه نتيجته، والفشل بيتقال (البند ٩٩٨)."""
    rows = list(results or [])
    ok = [r for r in rows if r.get("ok")]
    failed = [r for r in rows if not r.get("ok")]
    if failed:
        names = "، ".join(str(f.get("name") or f.get("id")) for f in failed)
        return {"ok": False, "done": ok, "failed": failed, "count": len(ok),
                "verdict": f"اتصدّر {len(ok)} من {len(rows)} — فشل: {names}"}
    return {"ok": True, "done": ok, "failed": [], "count": len(ok),
            "verdict": f"كل الملفات ({len(ok)}) اتصدّرت"}


def dedupe_ids(rows, key: str = "id") -> dict:
    """معرف متكرر بيتشال مع الحفاظ على الترتيب، والتعارض بيتسجل (البند ٩٩٩)."""
    seen: dict[str, str] = {}
    out, dupes, conflicts = [], [], []
    for row in rows or []:
        ident = str(row.get(key) or "")
        if not ident:
            out.append(row)
            continue
        name = str(row.get("name") or row.get("title") or "")
        if ident in seen:
            dupes.append(ident)
            if seen[ident] and name and seen[ident] != name:
                conflicts.append({"id": ident, "names": [seen[ident], name]})
            continue
        seen[ident] = name
        out.append(row)
    verdict = (f"اتشال {len(dupes)} تكرار" if dupes else "مفيش تكرار")
    if conflicts:
        verdict += f"، وفيه {len(conflicts)} معرف مرتبط باسمين مختلفين"
    return {"rows": out, "duplicates": dupes, "conflicts": conflicts, "verdict": verdict}


# ---------------------------------------------------------------- ١٠٠٠–١٠٠١ التواريخ

def parse_date(value: str, fmt: str) -> dict:
    """لكل مزود صيغة تاريخ، والمجهول بيترفض مش بيتفسّر تخمينيًا (البند ١٠٠٠)."""
    text = str(value or "").strip()
    if not text:
        return {"ok": False, "verdict": "تاريخ فاضي"}
    try:
        if fmt == "rfc3339":
            stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
            return {"ok": True, "datetime": stamp.isoformat(), "date_only": False,
                    "verdict": f"تاريخ ووقت: {stamp.isoformat()}"}
        if fmt == "unix":
            stamp = datetime.utcfromtimestamp(int(text))
            return {"ok": True, "datetime": stamp.isoformat(), "date_only": False,
                    "verdict": f"من Unix timestamp: {stamp.isoformat()}"}
        if fmt == "date":
            day = datetime.strptime(text, "%Y-%m-%d")
            return {"ok": True, "datetime": day.date().isoformat(), "date_only": True,
                    "verdict": f"تاريخ فقط: {day.date().isoformat()}"}
    except (ValueError, TypeError, OverflowError):
        return {"ok": False, "verdict": f"القيمة «{text}» مش بصيغة {fmt} — مرفوضة"}
    return {"ok": False, "verdict": f"صيغة تاريخ غير معروفة: {fmt}"}


def all_day_event(start: str, end: str | None = None, tz_offset: float = 0.0) -> dict:
    """اليوم الكامل مبيتحولش لموعد منتصف الليل بالتوقيت (البند ١٠٠١)."""
    try:
        first = datetime.strptime(str(start), "%Y-%m-%d")
    except (ValueError, TypeError):
        return {"ok": False, "verdict": "تاريخ اليوم الكامل لازم يكون YYYY-MM-DD"}
    last = first
    if end:
        try:
            last = datetime.strptime(str(end), "%Y-%m-%d")
        except (ValueError, TypeError):
            return {"ok": False, "verdict": "نهاية اليوم الكامل غير صالحة"}
        if last < first:
            return {"ok": False, "verdict": "نهاية الحدث قبل بدايته"}
    days = (last - first).days + 1
    return {"ok": True, "all_day": True, "start_date": first.date().isoformat(),
            "end_date": last.date().isoformat(), "days": days, "tz_shifted": False,
            "verdict": f"حدث يوم كامل {first.date()} ({days} يوم) من غير إزاحة توقيت"}


def event_bounds(start: str, end: str, instant_ok: bool = False) -> dict:
    """حدث بينتهي قبل ما يبدأ بيترفض (البند ١٠٠٢)."""
    try:
        a = datetime.fromisoformat(str(start))
        b = datetime.fromisoformat(str(end))
    except (ValueError, TypeError):
        return {"ok": False, "verdict": "أوقات الحدث غير صالحة"}
    if b < a:
        return {"ok": False, "verdict": "نهاية الحدث قبل بدايته — مرفوض"}
    if b == a and not instant_ok:
        return {"ok": False, "verdict": "حدث بمدة صفر — الخدمة مش بتدعم الأحداث اللحظية"}
    return {"ok": True, "minutes": int((b - a).total_seconds() // 60),
            "verdict": f"مدة الحدث {int((b - a).total_seconds() // 60)} دقيقة"}


# ---------------------------------------------------------------- ١٠٠٣–١٠٠٤ التكرار والتقويم

SUPPORTED_RRULE = ("FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "BYMONTHDAY")


def rrule_check(rule: str) -> dict:
    """خصائص تكرار غير مدعومة بترفض مش بتتسقط بصمت (البند ١٠٠٣)."""
    body = str(rule or "").strip().upper()
    if not body:
        return {"ok": False, "verdict": "مفيش قاعدة تكرار"}
    parts = dict(part.split("=", 1) for part in body.replace("RRULE:", "").split(";") if "=" in part)
    unknown = [k for k in parts if k not in SUPPORTED_RRULE]
    if unknown:
        return {"ok": False, "unknown": unknown,
                "verdict": "خصائص تكرار غير مدعومة: " + "، ".join(unknown) + " — مرفوضة"}
    freq = parts.get("FREQ", "")
    days = parts.get("BYDAY", "")
    summary = f"تكرار {freq}" + (f" أيام {days}" if days else "")
    if parts.get("UNTIL"):
        summary += f" لحد {parts['UNTIL']}"
    if parts.get("COUNT"):
        summary += f" عدد {parts['COUNT']}"
    return {"ok": True, "parts": parts, "summary": summary,
            "needs_preview": True,
            "verdict": f"{summary} — بيتعرض ملخصه قبل التنفيذ"}


def calendar_choice(calendars, chosen: str) -> dict:
    """الحدث بيتنشأ في التقويم اللي الطالب اختاره بالظبط (البند ١٠٠٤)."""
    rows = list(calendars or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش تقويمات متاحة"}
    if not chosen:
        if len(rows) == 1:
            return {"ok": True, "calendar": rows[0], "preview": rows[0].get("name"),
                    "verdict": f"التقويم الوحيد: {rows[0].get('name')}"}
        return {"ok": False, "calendars": [r.get("name") for r in rows],
                "verdict": "فيه أكتر من تقويم — محتاج اختيار صريح"}
    hit = next((r for r in rows if str(r.get("id")) == str(chosen)
                or str(r.get("name")) == str(chosen)), None)
    if hit is None:
        return {"ok": False, "verdict": f"التقويم {chosen} مش من التقويمات المتاحة"}
    return {"ok": True, "calendar": hit, "preview": hit.get("name"),
            "verdict": f"الحدث في تقويم {hit.get('name')}"}


# ---------------------------------------------------------------- ١٠٠٥–١٠٠٦ الحضور

def invite_guard(attendees, send_invites: bool = False) -> dict:
    """إضافة مشاركين بتبعت دعوات حقيقية — محتاجة موافقة منفصلة (البند ١٠٠٥)."""
    rows = list(attendees or [])
    if not rows:
        return {"ok": True, "attendees": [], "invites": False,
                "verdict": "مفيش مشاركين — مفيش دعوات"}
    if not send_invites:
        return {"ok": False, "attendees": rows, "invites": False, "needs_approval": True,
                "verdict": f"{len(rows)} مشارك هيتضافوا من غير إرسال دعوات — "
                           f"إرسال الدعوات محتاج موافقة منفصلة"}
    return {"ok": True, "attendees": rows, "invites": True,
            "verdict": f"دعوات هتتبعت لـ{len(rows)} مشارك"}


def rsvp_change(current: str, wanted: str, notify: bool = True) -> dict:
    """تغيير حالة الحضور بيبعت رد رسمي للمنظم (البند ١٠٠٦)."""
    states = ("accepted", "declined", "tentative", "needsAction")
    if wanted not in states:
        return {"ok": False, "verdict": f"حالة حضور غير معروفة: {wanted}"}
    if current == wanted:
        return {"ok": True, "changed": False, "verdict": "الحالة زي ما هي — مفيش رد بيتبعت"}
    return {"ok": not notify, "changed": True, "current": current, "wanted": wanted,
            "notifies_organizer": notify,
            "verdict": ("التغيير هيبعت رد رسمي للمنظم — محتاج موافقة"
                        if notify else f"الحالة هتتغير لـ{wanted} من غير إشعار")}


# ---------------------------------------------------------------- ١٠٠٧–١٠١٠ الاجتماعات

def meeting_link(provider: str, public: bool = False, waiting_room: bool = True) -> dict:
    """الاجتماع مش عام افتراضيًا، والرابط بيتعرض بعد النجاح (البند ١٠٠٧)."""
    name = str(provider or "").lower()
    if name not in ("zoom", "meet", "teams"):
        return {"ok": False, "verdict": f"مزوّد اجتماعات غير معروف: {provider}"}
    if public:
        return {"ok": False, "verdict": "الاجتماع العام مرفوض افتراضيًا — محتاج طلب صريح"}
    return {"ok": True, "provider": name, "public": False, "waiting_room": waiting_room,
            "link_after_success": True,
            "verdict": f"اجتماع {name} خاص" + (" بغرفة انتظار" if waiting_room else "")}


def workspace_match(selected: dict, connection: dict) -> dict:
    """مساحة العمل المختارة لازم تكون نفس مساحة الاتصال (البند ١٠٠٨)."""
    if not connection.get("workspace"):
        return {"ok": False, "verdict": "الاتصال مش مربوط بمساحة عمل معروفة"}
    if str(selected.get("workspace")) != str(connection.get("workspace")):
        return {"ok": False, "selected": selected.get("workspace"),
                "connected": connection.get("workspace"),
                "verdict": f"المساحة المختارة ({selected.get('workspace')}) مش مساحة الاتصال "
                           f"({connection.get('workspace')}) — مرفوض"}
    return {"ok": True, "workspace": connection.get("workspace"),
            "verdict": f"مساحة العمل: {connection.get('workspace')}"}


def private_channel(channel: dict, account: dict) -> dict:
    """القناة الخاصة محتاجة صلاحية، ومحتواها مش بيتستنتج من الاسم (البند ١٠٠٩)."""
    if channel.get("is_private") and not account.get("member"):
        return {"ok": False, "private": True,
                "verdict": "قناة خاصة والحساب مش عضو فيها — مفيش قراءة ولا استنتاج من الاسم"}
    return {"ok": True, "private": bool(channel.get("is_private")),
            "verdict": "القناة متاحة للقراءة"}


def channel_notice(channel: dict, text: str) -> dict:
    """رسالة في قناة كبيرة = إشعار لعدد كبير، والإشارات الجماعية محتاجة تأكيد (البند ١٠١٠)."""
    body = str(text or "")
    broadcast = bool(__import__("re").search(r"@(channel|here|all|everyone)", body))
    audience = channel.get("members")
    if broadcast:
        return {"ok": False, "broadcast": True, "audience": audience,
                "verdict": "النص فيه إشارة جماعية — محتاج تأكيد خاص قبل الإرسال"}
    return {"ok": True, "broadcast": False, "audience": audience,
            "verdict": (f"رسالة لقناة {channel.get('name')} "
                        f"({audience} عضو)" if audience else
                        f"رسالة لقناة {channel.get('name')} — عدد الجمهور غير متاح")}
