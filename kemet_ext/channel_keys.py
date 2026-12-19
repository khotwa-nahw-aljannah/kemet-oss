"""مفاتيح الهوية: نفس الرقم على قناتين = شخصين مختلفين، وده بالكود.

القاعدة: كل مفتاح بيبدأ بالقناة، والمفتاح مايحملش الرقم نفسه — بصمة قصيرة
منه بس، فأي لوج أو قاعدة بيانات بتخزّن المفاتيح مش بتسرّب رقم حد.
"""
from __future__ import annotations

import hashlib
import re

CHANNELS = ("wa", "tg", "app")
ALIASES = {"whatsapp": "wa", "telegram": "tg", "tg": "tg", "wa": "wa", "app": "app"}
SEP = ":"
KIND_RE = re.compile(r"^[a-z_]{1,16}$")
HANDLE_RE = re.compile(r"^\+?\d{5,20}$")


class ChannelKeyError(ValueError):
    """مفتاح مش صالح: قناة مش معروفة أو هاندل فاضي."""


def normalize_channel(channel: str) -> str:
    """أسماء القنوات موحّدة مع identity.py: telegram/whatsapp/app."""
    low = (channel or "").strip().lower()
    if low not in ALIASES:
        raise ChannelKeyError(f"قناة مش معروفة: {channel!r}")
    return ALIASES[low]


def normalize_handle(handle: str) -> str:
    """توحيد شكل الهاندل، ورفض أي حاجة مش رقم بعد التوحيد."""
    text = (handle or "").strip().lower()
    if SEP in text:
        raise ChannelKeyError("الهاندل مش فيه فاصل داخلي")
    text = text.replace(" ", "").replace("-", "").replace("_", "")
    if not HANDLE_RE.match(text):
        raise ChannelKeyError(f"هاندل مش رقمي: {handle!r}")
    return text


def handle_digest(handle: str) -> str:
    return hashlib.sha256(normalize_handle(handle).encode("utf-8")).hexdigest()[:16]


def key_for(channel: str, handle: str, kind: str = "memory") -> str:
    channel = normalize_channel(channel)
    kind = (kind or "memory").strip().lower() or "memory"
    if not KIND_RE.match(kind):
        raise ChannelKeyError(f"نوع مش صالح: {kind!r}")
    return SEP.join((channel, kind, handle_digest(handle)))


def split_key(key: str) -> tuple[str, str, str]:
    parts = (key or "").split(SEP)
    if len(parts) != 3 or parts[0] not in CHANNELS or not KIND_RE.match(parts[1]):
        raise ChannelKeyError(f"مفتاح مش معروف: {key!r}")
    return parts[0], parts[1], parts[2]


def same_person(a: str, b: str) -> bool:
    """نفس الشخص = نفس القناة ونفس الهاندل. القنوات المختلفة مش نفس الشخص."""
    try:
        return split_key(a) == split_key(b)
    except ChannelKeyError:
        return False


def handles_that_collide(channel_a: str, channel_b: str, handle: str) -> bool:
    """للاختبار الصريح: نفس الرقم على قناتين، هل بيتصادموا؟ لازم لأ."""
    return key_for(channel_a, handle) == key_for(channel_b, handle)


def group_key(channel: str, chat_id: str) -> str:
    """في الجروبات: الهوية هي الجروب، مش مرسل الرسالة."""
    if not (chat_id or "").strip():
        raise ChannelKeyError("chat_id مطلوب للجروب")
    return key_for(channel, chat_id, kind="group")
