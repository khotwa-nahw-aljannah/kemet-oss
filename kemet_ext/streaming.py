"""الرد المتدفق: كلمة كلمة، ومزوّد بديل لما يفشل — من غير كذب.

قاعدتان بتحكمان الملف ده:
١. لو المزوّد فشل **قبل** أي كلمة، بنجرّب اللي بعده بهدوء.
٢. لو فشل **بعد** ما الكلام ظهر للمستخدم، مفيش إعادة من الأول: بنقول
   إنه انقطع، وبنسيب اللي ظهر زي ما هو. إعادة المحاولة ساعتها بتخلي
   المستخدم يقرا نفس الكلام مرتين، وده أسوأ من الاعتراف بالانقطاع.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .providers import ProviderError
from .router import Ledger

# أخطاء معناها: مفيش فايدة من مزوّد تاني (طلب غلط أو مفتاح مرفوض).
FATAL = ("invalid_request", "content_policy")   # ٤٠١/٤٠٣ بتاعة مزوّد واحد


@dataclass
class StreamResult:
    ok: bool
    provider: str = ""
    text: str = ""
    partial: bool = False
    reason: str = ""
    tried: tuple[str, ...] = field(default_factory=tuple)
    emit_errors: tuple[str, ...] = field(default_factory=tuple)
    shown: str = ""          # اللي اتعرض فعلًا للمستخدم

    @property
    def delivered(self) -> str:
        """اللي وصل للمستخدم: المعروض لو فيه عرض متدفق، وإلا النص الكامل."""
        return self.shown or self.text


@dataclass
class DisplayBuffer:
    """تجميع الدلتات في تحديثات أكبر، لأن تعديل الرسالة لكل حرف إسراف."""
    min_chars: int = 12
    min_words: int = 2
    _pending: str = ""
    _shown: str = ""
    updates: int = 0

    def push(self, delta: str) -> str:
        """يرجّع اللي المفروض يتبعت دلوقتي (فاضي لو لسه بدري)."""
        self._pending += delta
        if len(self._pending) < self.min_chars and self._pending.count(" ") < self.min_words:
            return ""
        return self.flush()

    def flush(self) -> str:
        out = self._pending
        self._pending = ""
        if out:
            self._shown += out
            self.updates += 1
        return out

    @property
    def shown(self) -> str:
        return self._shown

    @property
    def pending(self) -> str:
        return self._pending


def _shown(buffer) -> str:
    return getattr(buffer, "shown", "") if buffer is not None else ""


def _safe_emit(on_delta, buffer, delta: str, errors: list) -> None:
    """إرسال التعديل للمستخدم مش من مسؤولية المزوّد: فشله مايتحسبش فشل مزوّد."""
    if on_delta is None:
        return
    piece = buffer.push(delta) if buffer is not None else delta
    if not piece:
        return
    try:
        on_delta(piece)
    except Exception as exc:  # noqa: BLE001 — التسليم بيقع، الرد بيكمل
        errors.append(type(exc).__name__)


def stream_with_fallback(
    capability: str,
    providers,
    open_stream,
    on_delta=None,
    *,
    is_fatal=lambda exc: getattr(exc, "kind", "") in FATAL,
    buffer: DisplayBuffer | None = None,
    deadline=None,
) -> StreamResult:
    """``open_stream(provider_name)`` يرجّع مكرّر دلتات أو يرفع ProviderError."""
    tried: list[str] = []
    delivered = ""
    last_reason = ""
    emit_errors: list[str] = []

    for info in providers:
        name = getattr(info, "name", str(info))
        tried.append(name)
        started = False
        stream = None
        try:
            stream = open_stream(name)
            for delta in stream:
                if deadline is not None and deadline():
                    return StreamResult(False, name, delivered, partial=bool(delivered),
                                        reason="الوقت خلص", tried=tuple(tried),
                                        emit_errors=tuple(emit_errors),
                                        shown=_shown(buffer))
                if not delta:
                    continue
                started = True
                delivered += delta
                _safe_emit(on_delta, buffer, delta, emit_errors)
        except ProviderError as exc:
            last_reason = exc.kind
            if started:
                if buffer is not None:
                    rest = buffer.flush()
                    if rest:
                        _safe_emit(on_delta, None, rest, emit_errors)
                return StreamResult(False, name, delivered, partial=True,
                                    reason="انقطع بعد ما بدأ", tried=tuple(tried),
                                    shown=_shown(buffer))
            if is_fatal(exc):
                return StreamResult(False, name, delivered, partial=False,
                                    reason=exc.kind, tried=tuple(tried),
                                    shown=_shown(buffer))
            continue
        except Exception:
            if started:
                if buffer is not None:
                    rest = buffer.flush()
                    if rest:
                        _safe_emit(on_delta, None, rest, emit_errors)
                return StreamResult(False, name, delivered, partial=True,
                                    reason="انقطع بعد ما بدأ", tried=tuple(tried),
                                    shown=_shown(buffer))
            last_reason = "error"
            continue
        finally:
            close = getattr(stream, "close", None)
            if callable(close):
                try:
                    close()          # المكرّر بيتقفل حتى لو خرجنا بدري
                except Exception:  # noqa: BLE001
                    pass

        if not delivered:
            last_reason = "empty"
            continue
        if buffer is not None:
            rest = buffer.flush()
            if rest:
                _safe_emit(on_delta, None, rest, emit_errors)
        return StreamResult(True, name, delivered, partial=False, tried=tuple(tried),
                            emit_errors=tuple(emit_errors), shown=_shown(buffer))

    return StreamResult(False, "", delivered, partial=bool(delivered),
                        reason=last_reason or "كل المزوّدين المجانيين فشلوا",
                        tried=tuple(tried), emit_errors=tuple(emit_errors),
                        shown=_shown(buffer))


def stream_capability(router, capability: str, open_stream, on_delta=None,
                      *, buffer: DisplayBuffer | None = None,
                      deadline=None) -> StreamResult:
    """نفس المسار، بس على قايمة المزوّدين بتاعة الrouter."""
    providers = [p for p in router.providers_for(capability) if router.has_room(p)]
    if not providers:
        return StreamResult(False, "", "", False, "no free provider for " + capability)
    result = stream_with_fallback(capability, providers, open_stream, on_delta,
                                  buffer=buffer, deadline=deadline)
    for name in result.tried:
        ledger = router.ledger.setdefault(name, Ledger())
        ledger.record("ok" if (result.ok and name == result.provider) else "error")
    if result.ok:
        router.used[result.provider] = router.used.get(result.provider, 0) + 1
    return result


def caption_for(result: StreamResult) -> str:
    """لو الرد انقطع، المستخدم لازم يعرف — من غير لغة تقنية."""
    if result.ok:
        return ""
    if result.partial:
        return "الكلام اتقطع في النص. اللي فوق ده اللي وصل."
    return "مقدرتش أجيب رد دلوقتي — جرّب تاني بعد شوية."
