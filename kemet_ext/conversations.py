"""قايمة المحادثات: محادثة جديدة، تقسيم بالتواريخ، تعديل الاسم، مسح، وبحث.

تخزين محلي بالكامل (زي باقي البروتوتايب): مفيش سيرفر ولا حساب. الترتيب في الواجهة
بيتبع لغة الواجهة (عربي = الشريط يمين)، والموبايل بيحوّل الشريط لـDrawer.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

GROUPS = ("المحادثة المشتركة", "النهاردة", "أمس", "آخر ٧ أيام", "أقدم")
SHARED_ID = "conv-shared"
SHARED_TITLE = "المحادثة المشتركة"
CHANNELS = ("telegram", "whatsapp", "app")
DRAWER_BREAKPOINT = 720


def _new_id(title: str, now: str) -> str:
    return "conv-" + hashlib.sha256(f"{title}|{now}".encode()).hexdigest()[:10]


@dataclass
class Message:
    who: str            # user | kemet
    text: str
    at: str


@dataclass
class Conversation:
    id: str
    title: str
    created: str
    messages: list[Message] = field(default_factory=list)
    deleted: bool = False

    @property
    def last(self) -> str:
        return self.messages[-1].text if self.messages else ""

    @property
    def last_at(self) -> str:
        return self.messages[-1].at if self.messages else self.created


class ConversationStore:
    """مخزن المحادثات: كل محادثة منفصلة بتاريخها ورسايلها."""

    def __init__(self, today: str) -> None:
        self.today = today
        self.items: dict[str, Conversation] = {}
        # خيط واحد متصل بين تيليجرام وواتساب والتطبيق — مفيش قايمة محادثات هناك
        self.items[SHARED_ID] = Conversation(id=SHARED_ID, title=SHARED_TITLE,
                                             created=f"{today}T00:00:00")
        self.current: str | None = None

    # ---- إنشاء وفتح
    def new(self, title: str = "محادثة جديدة", now: str | None = None) -> Conversation:
        stamp = now or f"{self.today}T00:00:00"
        conv = Conversation(id=_new_id(title, stamp), title=title, created=stamp)
        self.items[conv.id] = conv
        self.current = conv.id
        return conv

    def open(self, conv_id: str) -> dict:
        conv = self.items.get(conv_id)
        if conv is None or conv.deleted:
            return {"ok": False, "conversation": None,
                    "verdict": f"المحادثة {conv_id} مش موجودة"}
        self.current = conv_id
        return {"ok": True, "conversation": conv,
                "verdict": f"المحادثة «{conv.title}» مفتوحة ({len(conv.messages)} رسالة)"}

    def say(self, who: str, text: str, now: str | None = None,
            channel: str = "app") -> dict:
        if channel in ("telegram", "whatsapp"):
            # أي رسالة من قناة خارجية بتدخل المشتركة بس، مهما كان المفتوح
            conv = self.items[SHARED_ID]
            conv.messages.append(Message(who, str(text), now or f"{self.today}T00:00:00"))
            return {"ok": True, "conversation": conv, "channel": channel,
                    "title": conv.title,
                    "verdict": f"رسالة {channel} دخلت المحادثة المشتركة"}
        conv = self.items.get(self.current or "")
        if conv is None or conv.deleted:
            return {"ok": False, "verdict": "مفيش محادثة مفتوحة — اعمل محادثة جديدة الأول"}
        conv.messages.append(Message(who, str(text), now or f"{self.today}T00:00:00"))
        if conv.title == "محادثة جديدة" and who == "user":
            conv.title = str(text).strip()[:60] or conv.title
        return {"ok": True, "conversation": conv, "title": conv.title,
                "verdict": f"اتسجلت رسالة في «{conv.title}»"}

    # ---- ترتيب وتقسيم
    def group_of(self, conv: Conversation) -> str:
        when = _day(conv.last_at) or _day(self.today)
        today = _day(self.today)
        if when is None or today is None:
            return "أقدم"
        gap = (today - when).days
        if gap <= 0:
            return "النهاردة"
        if gap == 1:
            return "أمس"
        if gap <= 7:
            return "آخر ٧ أيام"
        return "أقدم"

    def sidebar(self) -> list[dict]:
        """الشريط الجانبي جاهز للعرض: مجموعات، وكل صف بعنوانه وآخر رسالة ووقته."""
        rows = [c for c in self.items.values() if not c.deleted]
        rows.sort(key=lambda c: c.last_at, reverse=True)
        shared = [c for c in rows if c.id == SHARED_ID]
        rows = shared + [c for c in rows if c.id != SHARED_ID]
        out = []
        for name in GROUPS:
            if name == "المحادثة المشتركة":
                group = [c for c in rows if c.id == SHARED_ID]
            else:
                group = [c for c in rows if c.id != SHARED_ID and self.group_of(c) == name]
            if not group:
                continue
            out.append({"group": name, "items": [
                {"id": c.id, "title": c.title, "last": c.last,
                 "time": _clock(c.last_at), "active": c.id == self.current,
                 "shared": c.id == SHARED_ID,
                 "channels": list(CHANNELS) if c.id == SHARED_ID else ["app"]}
                for c in group]})
        return out

    # ---- تعديل ومسح وبحث
    def rename(self, conv_id: str, title: str) -> dict:
        conv = self.items.get(conv_id)
        clean = str(title or "").strip()
        if conv is None or conv.deleted:
            return {"ok": False, "verdict": "المحادثة مش موجودة"}
        if not clean:
            return {"ok": False, "verdict": "الاسم الفاضي مرفوض — المحادثة محتاجة اسم"}
        old, conv.title = conv.title, clean[:60]
        return {"ok": True, "from": old, "to": conv.title,
                "verdict": f"الاسم اتغير من «{old}» لـ«{conv.title}»"}

    def delete(self, conv_id: str) -> dict:
        conv = self.items.get(conv_id)
        if conv is None:
            return {"ok": False, "verdict": "المحادثة مش موجودة"}
        conv.deleted = True
        if self.current == conv_id:
            self.current = None
        return {"ok": True, "verdict": f"«{conv.title}» اتمسحت من القايمة"}

    def search(self, query: str) -> list[dict]:
        q = str(query or "").strip()
        if not q:
            return []
        hits = []
        for conv in self.items.values():
            if conv.deleted:
                continue
            in_title = q in conv.title
            bodies = [m.text for m in conv.messages if q in m.text]
            if in_title or bodies:
                hits.append({"id": conv.id, "title": conv.title,
                             "in_title": in_title, "matches": len(bodies)})
        hits.sort(key=lambda h: (-h["in_title"], -h["matches"]))
        return hits


def _day(text: str) -> date | None:
    try:
        return datetime.fromisoformat(str(text)).date()
    except (ValueError, TypeError):
        return None


def _clock(text: str) -> str:
    try:
        return datetime.fromisoformat(str(text)).strftime("%H:%M")
    except (ValueError, TypeError):
        return ""


def layout(lang: str = "ar", width: int = 1200) -> dict:
    """مكان الشريط وحالته: يمين في العربي، شمال في الإنجليزي، وDrawer على الموبايل."""
    rtl = str(lang).lower().startswith(("ar", "he", "fa", "ur"))
    drawer = int(width) < DRAWER_BREAKPOINT
    return {"rtl": rtl, "side": "يمين" if rtl else "شمال", "drawer": drawer,
            "verdict": (f"الشريط {'يمين' if rtl else 'شمال'} — "
                        + ("Drawer على الموبايل" if drawer else "ثابت على الشاشة الكبيرة"))}
