"""الباب الواحد: رسالة داخلة → رد واحد.

الترتيب: مسار سريع محلي، وإلا الموديل، وإلا كلام صادق إن مفيش موديل.
ومفيش رد بيدّعي حاجة مش حصلت: لا الموديل بيتخمّن مكانه، ولا الأرقام بتعدّي
من غير ما تتقال إنها من غير مصدر.
"""
from __future__ import annotations

import asyncio

from dataclasses import dataclass, field
from typing import Callable

from . import (claim_guard, dialect, dispatch, honesty, i18n, langdetect,
               sentence_stream, server_privacy, textsafe)

NO_MODEL = "الحاجة دي محتاجة الموديل، ومفيش موديل متوصّل دلوقتي — مش هخمّن."
MODEL_FAILED = "الموديل مش راضي يرد دلوقتي — مش هخمّن."
NUMBERS_CAVEAT = "(الأرقام دي من غير مصدر عندي — راجعها قبل ما تعتمد عليها.)"
MAX_INPUT_CHARS = 4000
TOO_LONG = "الرسالة طويلة أوي — قسّمها على رسالتين وأنا أرد على كل واحدة."


@dataclass
class Answer:
    text: str = ""
    source: str = "none"
    capability: str = ""
    artifact: bytes = b""
    mime: str = ""
    notes: list[str] = field(default_factory=list)


def _prepare(body: str, fast, *, search, source: str, notes: list[str]):
    """يجهّز اللي بيتبعت للمزوّد: تطبيع لهجة، مصادر بحث، وحمولة منضّفة."""
    prompt = dialect.normalize(body) if dialect.improved(body) else body
    if prompt != body:
        notes.append("اتطبّعت اللهجة قبل الموديل")

    citations: list[str] = []
    if search is not None and fast.capability == "live_web":
        try:
            outcome = search(body)
        except Exception as exc:  # noqa: BLE001 — البحث الواقع مش بيكسر الرد
            outcome = None
            notes.append(f"البحث وقع: {type(exc).__name__}")
        if outcome is not None and getattr(outcome, "ok", False) and outcome.results:
            lines = [f"- {r.title}: {r.snippet} ({r.url})" for r in outcome.results]
            prompt = f"{prompt}\n\nمصادر:\n" + "\n".join(lines)
            source = source or outcome.results[0].url
            citations = [f"{r.title} — {r.url}" for r in outcome.results]
            notes.append(f"مصادر: {len(citations)}")
        elif outcome is not None:
            notes.append("البحث مجابش نتايج")

    payload = server_privacy.build(prompt)
    server_privacy.assert_no_identity(payload)
    if payload.task_text != prompt:
        notes.append("اتشالت الأرقام/الإيميلات/المعرّفات قبل الموديل")
    return payload, citations, source


def _resolve_language(text: str, requested: str, settings, person_id: str) -> str:
    """لغة الرد: المثبّتة لو الشخص ثبّت، وإلا لغة رسالته، وإلا آخر لغة اتكلم بيها."""
    pinned = ""
    previous = ""
    if settings is not None and person_id:
        current = settings.get(person_id)
        previous = current.last_language or ""
        if current.pinned:
            pinned = current.language
    if pinned:
        return pinned
    if requested and requested not in ("auto", ""):
        code = i18n.normalise_code(requested)
    else:
        code = langdetect.detect_code(text, previous=previous)
    if settings is not None and person_id:
        settings.remember_spoken(person_id, code)
    return code


def _finish(out: str, *, capability: str, source: str, notes: list[str],
            citations: list[str], language: str = i18n.DEFAULT_LANGUAGE) -> Answer:
    """آخر خطوة: فحص الصدق، تنبيه الأرقام، والمصادر."""
    t = i18n.translator(language)
    body = (out or "").strip()
    if not body:
        return Answer(text=t("empty_answer"), source="none",
                      capability=capability, notes=notes + ["رد فاضي"])
    cleaned = textsafe.clean(body)
    if textsafe.has_code(body):
        # الكود محمي جوه clean، فبننضّف الكلام حواليه ونتأكد إن الكود ما اتلمسش.
        if textsafe.preserves_code(body, cleaned):
            body = cleaned
            notes.append("فيه كود — الكود اتساب زي ما هو")
        else:
            notes.append("فيه كود — النص اتساب زي ما هو (التنظيف كان بيلمس الكود)")
    else:
        body = cleaned

    real_source = bool(citations) or (source or "").strip().lower() not in ("", "model", "none")
    if not real_source and claim_guard.extract_numbers(body):
        body = body + "\n" + t("numbers_caveat")
        notes.append("أرقام من غير مصدر")

    broken = honesty.check(body, [], has_history=False)
    if "invented_history" in broken:
        body = t("invented_history")
        notes.append("ادّعى تاريخ مش موجود")
    if "claim_without_result" in broken:
        body = body + "\n" + t("claim_without_result")
        notes.append("ادّعى نتيجة من غير تحقق")

    if citations:
        body = body + "\n\n" + "\n".join(citations)
    return Answer(text=body, source="model", capability=capability, notes=notes)


async def respond_async(text: str, **kwargs) -> Answer:
    """نفس `respond` من غير ما تحجب الـevent loop.

    نداء الموديل بيتنفّذ في خيط عامل (`asyncio.to_thread`)، فالخادم يفضل
    يخدم رسايل تانية في نفس الوقت. الرد المتدفق بيفضل زي ما هو: الدلتات
    بتوصل للـsink من الخيط العامل.
    """
    return await asyncio.to_thread(lambda: respond(text, **kwargs))



def _call_model(model, text: str, person: str | None) -> str:
    """بينادي الموديل بالشخص لو بيدعمه، وبالنص بس لو دالة قديمة.

    فيه نماذج بديلة (اختبارات ومسارات قديمة) بتاخد النص لوحده؛ كسرها بتغيير
    التوقيع بيحوّل الرد لـ«none» بصمت.
    """
    import inspect

    try:
        params = inspect.signature(model).parameters
    except (TypeError, ValueError):
        return model(text)
    if "person" in params:
        return model(text, person=person)
    return model(text)


def respond(
    text: str,
    *,
    store=None,
    book=None,
    model: Callable[[str], str] | None = None,
    source: str = "",
    search: Callable[[str], object] | None = None,
    stream: Callable[..., str] | None = None,
    on_delta: Callable[[str], None] | None = None,
    language: str = "auto",
    settings=None,
    person_id: str = "",
    tutor_store=None,
) -> Answer:
    """رد واحد على رسالة واحدة. `source` = مصدر الموديل لو عنده واحد.

    `language` بتغيّر نصوص الكيميت نفسها (الرفض، التحذير، المهلة) — مش رد الموديل.
    """
    language = _resolve_language(text, language, settings, person_id)
    # الترجمة بتستخدم نفس الموديل عند أول استخدام لأي لغة، وبعدها الكاش.
    t = i18n.translator(language, model=model)
    body = (text or "").strip()
    if not body:
        return Answer(text=t("empty_message"), source="none", capability="empty",
                      notes=["رسالة فاضية"])
    if len(body) > MAX_INPUT_CHARS:
        return Answer(text=t("too_long"), source="none", capability="too_long",
                      notes=[f"مدخل {len(body)} حرف"])

    fast = dispatch.handle(body, store=store, book=book, settings=settings,
                           person_id=person_id, tutor_store=tutor_store)
    if fast.handled:
        return Answer(text=fast.text, source="fast", capability=fast.capability,
                      artifact=fast.artifact, mime=fast.mime, notes=list(fast.notes))

    if model is None and stream is None:
        # من غير موديل: نتايج البحث نفسها رد مفيد وصادق، مش «محتاج موديل».
        if search is not None and fast.capability == "live_web":
            try:
                outcome = search(body)
            except Exception:  # noqa: BLE001
                outcome = None
            if outcome is not None and getattr(outcome, "ok", False) and outcome.results:
                lines = [f"- {r.title}: {r.snippet} ({r.url})" for r in outcome.results]
                return Answer(text="\n".join(lines), source="search",
                              capability=fast.capability,
                              notes=[f"مصادر: {len(lines)}", "مفيش موديل — النتايج زي ما هي"])
        return Answer(text=t("no_model"), source="none", capability=fast.capability,
                      notes=["مفيش موديل متوصّل"])

    notes: list[str] = []
    payload, citations, source = _prepare(body, fast, search=search, source=source,
                                          notes=notes)

    if stream is not None:
        # مسار متدفق: الجملة بتتفحص قبل ما تظهر، والنص النهائي هو اللي بيتسجل.
        guard = sentence_stream.guarded(on_delta)
        sink = guard.feed if guard is not None else on_delta
        try:
            out = stream(payload.task_text, sink) if sink is not None \
                else stream(payload.task_text)
        except sentence_stream.Blocked:
            # جملة اتمنعت: ده مش عطل مزوّد، والعرض وقف عند النص الآمن.
            out = guard.shown if guard is not None else ""
        except Exception as exc:  # noqa: BLE001
            return Answer(text=MODEL_FAILED, source="none", capability=fast.capability,
                          notes=notes + [f"خطأ من الموديل: {type(exc).__name__}"])
        finally:
            server_privacy.purge(payload)
        notes.append("اتدفّق")
        if guard is not None:
            notes.append(f"تحديثات معروضة: {guard.emissions}")
            out = guard.flush() if not guard.blocked else guard.shown
            if guard.blocked:
                notes.append(f"جملة اتمنعت: {guard.blocked}")
                return Answer(
                    text=(guard.shown + "\n\n(" + t("stopped_here") + ": "
                          + guard.blocked + ")").strip(),
                    source=source, capability=fast.capability, notes=notes)
        return _finish(out, capability=fast.capability, source=source, notes=notes,
                       citations=citations, language=language)

    try:
        raw = _call_model(model, payload.task_text, person_id or None)
    except Exception as exc:  # noqa: BLE001 — الرد لازم يفضل حقيقي
        return Answer(text=t("model_failed"), source="none", capability=fast.capability,
                      notes=notes + [f"خطأ من الموديل: {type(exc).__name__}"])
    finally:
        server_privacy.purge(payload)

    return _finish(raw, capability=fast.capability, source=source, notes=notes,
                   citations=citations, language=language)
