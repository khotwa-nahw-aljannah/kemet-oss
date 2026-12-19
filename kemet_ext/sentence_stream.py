"""حارس على مستوى الجملة: الجملة بتتفحص قبل ما تظهر للمستخدم.

قبل كده كان الرد كله بيتفحص بعد ما يخلص، فالدفق كان بيوصل للمستخدم قبل
الفحص — يعني الفحص ماكانش بيحمي حد. هنا كل جملة بتتفحص لوحدها، ولو جملة
وقعت الحارس بيوقف العرض وبيرجّع النص الآمن اللي اتقال لحد اللحظة دي.

`sink(text)` هو اللي بيوصل للمستخدم (تعديل رسالة موجودة، مش رسالة جديدة).
"""
from __future__ import annotations

from typing import Callable

from . import honesty

# نهاية جملة عربي وإنجليزي: علامة استفهام/تعجب/نقطة، وسطر جديد.
BOUNDARIES = "؟?؟!.\n…"
MIN_CHARS = 24          # مش بنعمل تعديل لكل حرف
MAX_CHARS = 3500        # سقف رسالة تليجرام الواحدة


class Blocked(Exception):
    """جملة مرفوضة: العرض بيقف، والنص اللي قبلها هو اللي بيتقال."""

    def __init__(self, reason: str, shown: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.shown = shown


def default_check(text: str) -> str:
    """سبب المنع، أو نص فاضي لو الجملة عدّت."""
    broken = honesty.check(text, [], has_history=False)
    if "invented_history" in broken:
        return "ادّعى تاريخ مش موجود"
    if "claim_without_result" in broken:
        return "ادّعى نتيجة من غير تحقق"
    return ""


class SentenceGuard:
    def __init__(self, sink: Callable[[str], None], *,
                 check: Callable[[str], str] | None = None,
                 min_chars: int = MIN_CHARS, max_chars: int = MAX_CHARS) -> None:
        self.sink = sink
        self.check = check or default_check
        self.min_chars = max(1, int(min_chars))
        self.max_chars = max(self.min_chars, int(max_chars))
        self.buffer = ""          # كل اللي جاي من الموديل
        self.shown = ""           # اللي عدّى الفحص
        self.pending = ""         # جملة لسه مكمّلتش
        self.blocked = ""         # سبب وقف العرض
        self.emissions = 0
        self._shown_chars = 0     # طول آخر نص اتفرض على المستخدم

    # -- العرض ------------------------------------------------------------
    def _emit(self) -> None:
        text = self.shown.rstrip()
        if not text or len(text) > self.max_chars:
            return
        try:
            self.sink(text)
        except Exception:  # noqa: BLE001 — فشل العرض مش فشل المزوّد
            return
        self.emissions += 1
        self._shown_chars = len(text)

    def _accept(self, sentence: str) -> None:
        if not sentence:
            return
        reason = self.check(self.shown + sentence)
        if reason:
            self.blocked = reason
            self.pending = ""
            raise Blocked(reason, self.shown)
        self.shown += sentence
        if len(self.shown) - self._shown_chars >= self.min_chars:
            self._emit()

    # -- الواجهة ----------------------------------------------------------
    def feed(self, delta: str) -> None:
        if self.blocked:
            return
        piece = delta or ""
        self.buffer += piece
        self.pending += piece
        while True:
            cut = _boundary_index(self.pending)
            if cut is None:
                return
            sentence, self.pending = self.pending[:cut], self.pending[cut:]
            self._accept(sentence)

    def flush(self) -> str:
        """آخر جملة ناقصة، وبعدها النص الكامل اللي عدّى الفحص."""
        if not self.blocked and self.pending.strip():
            try:
                self._accept(self.pending)
            except Blocked:
                pass
            self.pending = ""
        if not self.blocked and len(self.shown.rstrip()) > self._shown_chars:
            self._emit()
        return self.shown


def _boundary_index(text: str) -> int | None:
    """مكان نهاية أول جملة في النص، أو None لو لسه مكملتش."""
    for index, char in enumerate(text):
        if char in BOUNDARIES:
            return index + 1
    return None


def guarded(on_delta: Callable[[str], None] | None, **kwargs) -> SentenceGuard | None:
    """حارس حوالين `on_delta` لو فيه عرض متدفق، وإلا None."""
    if on_delta is None:
        return None
    return SentenceGuard(on_delta, **kwargs)
