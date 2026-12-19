"""رد متدفق على قناة حقيقية: أول جزء بيتبعت، والباقي بيعدّل نفس الرسالة.

تعديل الرسالة بدل إرسال رسالة جديدة معناه إن اللي بيكلم كيميت بيشوف رد واحد
بيكبر، مش سيل رسايل. والحارس (`sentence_stream`) بيقف قبل أي جملة مرفوضة،
فاللي ظاهر للمستخدم هو الكلام اللي عدّى الفحص بس.

الواجهة مقصودة تكون بسيطة: `send(text) -> message_id` و`edit(message_id, text)`،
فنفس الكود بيشتغل على تيليجرام (`sendMessage` / `editMessageText`) وعلى أي
قناة تانية بنفس الشكل.
"""
from __future__ import annotations

from typing import Callable

from . import sentence_stream, textsafe


class LiveReply:
    def __init__(self, send: Callable[[str], str],
                 edit: Callable[[str, str], None], *,
                 check: Callable[[str], str] | None = None,
                 min_chars: int = sentence_stream.MIN_CHARS,
                 max_chars: int = sentence_stream.MAX_CHARS) -> None:
        if send is None or edit is None:
            raise ValueError("الرد المتدفق محتاج دالتين: إرسال وتعديل")
        self._send = send
        self._edit = edit
        self.message_id = ""
        self.sends = 0
        self.edits = 0
        self.failures = 0
        self._last = ""
        self.guard = sentence_stream.SentenceGuard(
            self._show, check=check, min_chars=min_chars, max_chars=max_chars)

    # -- العرض ------------------------------------------------------------
    def _show(self, text: str) -> None:
        if text == self._last:
            return
        try:
            if not self.message_id:
                self.message_id = str(self._send(text) or "")
                self.sends += 1
            else:
                self._edit(self.message_id, text)
                self.edits += 1
        except Exception:  # noqa: BLE001 — فشل العرض مش فشل الموديل
            self.failures += 1
            return
        self._last = text

    # -- الواجهة ----------------------------------------------------------
    def feed(self, delta: str) -> None:
        try:
            self.guard.feed(delta)
        except sentence_stream.Blocked:
            # الحارس وقّف العرض بنفسه، والحالة محفوظة في `guard.blocked`
            return

    def finalize(self) -> dict:
        """يقفل الرد: يعرض آخر نص آمن ويرجّع حالة العرض."""
        shown = self.guard.shown
        if not self.guard.blocked:
            shown = self.guard.flush()
        if shown.strip():
            limit = self.guard.max_chars
            if len(shown) <= limit:
                self._show(shown)
            else:
                # أطول من رسالة واحدة: الباقي بيتفتح رسالة جديدة بنفس الأسلوب
                chunks = textsafe.split_long(shown, limit=limit)
                self._show(chunks[0])
                for extra in chunks[1:]:
                    self.message_id = ""
                    self._last = ""
                    self._show(extra)
        return {
            "text": shown,
            "blocked": self.guard.blocked,
            "message_id": self.message_id,
            "sends": self.sends,
            "edits": self.edits,
            "failures": self.failures,
        }

    @property
    def shown(self) -> str:
        return self.guard.shown
