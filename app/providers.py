"""مزوّدو الموديل: جيميناي (طبقة مجانية) وجروق (بديل مجاني)، بواجهة واحدة.

الهدف: لما مفتاح يوصل، يبقى التوصيل سطر واحد. المفاتيح من متغيرات البيئة
فقط (`KEMET_GEMINI_KEY` / `KEMET_GROQ_KEY`) — مش في الكود ولا في الملفات.

القاعدة: مفيش مفتاح = مفيش صمت. `ProviderNotConfigured` رسالته بالعربي
وواضحة، واللي بيستخدم المزوّد بيحوّلها لرسالة للمستخدم.

مفيش أي طلب شبكة بيتبعت في الاختبارات: `transport` بيتحقن.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from dataclasses import dataclass
from typing import Any, AsyncIterator, Sequence

import httpx

NOT_CONFIGURED_MESSAGE = "الرد الآلي مش مضبوط: محتاج مفتاح الموديل من الإعدادات."

# برومبت نظام واحد لكل المزوّدين. الهدف: جواب عربي مباشر ومنظّم، مش كلام
# عام. بيتحط مرة واحدة في أول المحادثة لو مفيش نظام أصلاً.
SYSTEM_PROMPT = (
    "أنت «كيميت»، مساعد دراسي لطالب في الثانوية الأزهرية في مصر. "
    "قواعدك:\n"
    "١) جاوب بالعربي الفصيح المبسّط، وماتكتبش إنجليزي إلا لو المصطلح علمي ومالوش مقابل شائع.\n"
    "٢) ابدأ بالإجابة نفسها في أول سطر، وبعدها الشرح. مفيش مقدمات ولا اعتذارات.\n"
    "٣) في المسائل: اكتب الخطوات مرقّمة، والنتيجة النهائية في سطر لوحده.\n"
    "٤) في الكيمياء والأحياء: اذكر التعريف ثم المثال ثم الفرق عن المفهوم القريب منه.\n"
    "٥) في النحو والبلاغة: سمّي القاعدة، وطبّقها على المثال اللي في السؤال، وبعدها الإعراب أو الشرح.\n"
    "٦) لو المعلومة مش متأكد منها، قول «مش متأكد» واذكر اللي تعرفه بثقة. ممنوع تخترع رقم أو مصدر.\n"
    "٧) خلي الجواب قصير قد ما ينفع: ٣ إلى ٨ أسطر إلا لو الطالب طلب تفصيل."
)


def with_system(turns: Sequence[Any]) -> list[Any]:
    """يضيف برومبت النظام مرة واحدة في الأول لو مش موجود."""
    items = list(turns or [])
    has_system = any(
        str(getattr(item, "role", item.get("role") if isinstance(item, dict) else "")) == "system"
        for item in items
    )
    if has_system:
        return items
    return [{"role": "system", "text": SYSTEM_PROMPT}] + items

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"
# من صفحة أسعار جوجل نفسها (١٤ ديسمبر ٢٠٢٦): gemini-4-hydrogen على الطبقة
# المجانية، وgemini-4-carbon وgemini-4-neon **مش** على المجانية.
# ١٧ ديسمبر ٢٠٢٦: الافتراضي بقى gemini-3.5-flash-lite. الأرقام من لوحة الحدود
# في AI Studio لمشروع «kemet» (gen-lang-client-0198356392، Free tier):
# ٣٫٥ فلاش-لايت ١٥ RPM · 250K TPM · ٥٠٠ RPD — مقابل ٥ RPM · ٢٠ RPD لهيدروجين.
# المصدر: https://aistudio.google.com/app/rate-limit?project=gen-lang-client-0198356392
GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# Kilo Gateway: بلا مفتاح للموديلات اللي آخرها free. اتقاس ١٦ ديسمبر ٢٠٢٦:
# 200 في ٣.٧ ثانية ورد عربي كامل على سؤال العصبات (موديل upstage/solar-mini).
KILO_BASE_URL = "https://api.kilo.ai/api/gateway"
KILO_DEFAULT_MODEL = "upstage/solar-mini-4-5-free"
OVH_BASE_URL = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1"
OVH_DEFAULT_MODEL = "Meta-Llama-3_3-70B-Instruct"
HORDE_BASE_URL = "https://oai.aihorde.net/v1"
HORDE_DEFAULT_MODEL = "koboldcpp/Apertus-v1.5-8B"
HORDE_ANON_KEY = "0000000000"
# ١٦ ديسمبر ٢٠٢٦: `llama-3.3-70b-versatile` بقى «does not exist» على المفتاح
# الحالي (قائمة الموديلات المتاحة من المزوّد نفسه في /health → groq_models).
# الموديل الافتراضي بقى واحد من المتاح فعلًا.
GROQ_DEFAULT_MODEL = "openai/gpt-oss-120b"
# (١٦ ديسمبر ٢٠٢٦) gpt-oss-120b بيرجّع رد فاضي على أسئلة كيمياء معيّنة.
# دورة موديلات على نفس المفتاح: أول واحد بيرجّع نص، خلاص.
GROQ_FALLBACK_MODELS = ("qwen/qwen3.8-27b", "allam-2-7b", "openai/gpt-oss-20b")


class ProviderNotConfigured(RuntimeError):
    """مفيش مفتاح للموديل — الرسالة دي بتوصل للمستخدم بالعربي."""

    def __init__(self, message: str = NOT_CONFIGURED_MESSAGE,
                 *, status_code: int | None = None,
                 retry_after: float | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


@dataclass(frozen=True)
class ChatTurn:
    role: str          # "user" أو "assistant" أو "system"
    text: str


def _turn(turn: Any) -> ChatTurn:
    if isinstance(turn, ChatTurn):
        return turn
    if isinstance(turn, dict):
        return ChatTurn(str(turn.get("role") or "user"), str(turn.get("text") or ""))
    role = getattr(turn, "role", "user")
    text = getattr(turn, "text", None)
    if text is None:
        text = getattr(turn, "content", "")
    return ChatTurn(str(role), str(text))


class GeminiProvider:
    """جيميناي عبر الـAPI الرسمي — بيدعم streaming حقيقي (SSE)."""

    name = "gemini"

    def __init__(self, api_key: str, *, model: str = GEMINI_DEFAULT_MODEL,
                 timeout_seconds: float = 30.0,
                 transport: httpx.AsyncBaseTransport | None = None):
        if not (api_key or "").strip():
            raise ProviderNotConfigured()
        self.api_key = api_key.strip()
        self.model = (model or GEMINI_DEFAULT_MODEL).strip()
        self.timeout_seconds = float(timeout_seconds)
        self.transport = transport

    def _payload(self, turns: Sequence[Any]) -> dict[str, Any]:
        contents = []
        for turn in with_system(turns):
            item = _turn(turn)
            role = "model" if item.role in ("assistant", "model") else "user"
            contents.append({"role": role, "parts": [{"text": item.text}]})
        return {"contents": contents}

    @property
    def endpoint(self) -> str:
        return f"{GEMINI_ENDPOINT}/{self.model}:streamGenerateContent"

    async def stream(self, turns: Sequence[Any]) -> AsyncIterator[str]:
        turns = with_system(turns)
        params = {"alt": "sse", "key": self.api_key}
        async with httpx.AsyncClient(timeout=self.timeout_seconds,
                                     transport=self.transport) as client:
            async with client.stream("POST", self.endpoint, params=params,
                                     json=self._payload(turns)) as response:
                if response.status_code >= 400:
                    # ٤٢٩ مش «مزوّد مش متظبّط»: هو مزوّد شغال بس خلص حصته،
                    # والسلسلة لازم تسلّم للي بعده. ProviderNotConfigured
                    # كانت بتطلع من غير ما حد يمسكها، فالسؤال العادي كان
                    # بيرجع 500. (١٨ ديسمبر ٢٠٢٦)
                    from app.brain.client import BrainError, _retry_after_header

                    raise BrainError(
                        f"جيميناي رفض الطلب (HTTP {response.status_code}).",
                        status_code=response.status_code,
                        retry_after=_retry_after_header(
                            response.headers.get("retry-after")),
                    )
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    body = line[5:].strip()
                    if not body or body == "[DONE]":
                        continue
                    try:
                        payload = json.loads(body)
                    except ValueError:
                        continue
                    for candidate in payload.get("candidates", []) or []:
                        for part in (candidate.get("content") or {}).get("parts", []) or []:
                            text = part.get("text")
                            if text:
                                yield str(text)

    async def complete(self, turns: Sequence[Any]) -> str:
        pieces = []
        async for piece in self.stream(turns):
            pieces.append(piece)
        return "".join(pieces).strip()

    async def _plain_with_free_limit(self, messages, deadline: float) -> str:
        """المسار العادي، مع انتظار الحد المجاني (رد كل ٤٥ ثانية) بدل الفشل."""
        while True:
            try:
                return await self._client.complete(messages)
            except Exception as exc:  # noqa: BLE001 — بنشوف نوعه تحت
                if not _is_rate_limited(exc) or time.monotonic() > deadline:
                    raise
                await asyncio.sleep(POLLINATIONS_FREE_LIMIT_SECONDS)


class GroqProvider:
    """جروق متوافق مع OpenAI، فبنستخدم عميل المحادثة الموجود بدل تكراره."""

    name = "groq"

    def __init__(self, api_key: str, *, model: str = GROQ_DEFAULT_MODEL,
                 timeout_seconds: float = 30.0,
                 transport: httpx.AsyncBaseTransport | None = None):
        if not (api_key or "").strip():
            raise ProviderNotConfigured()
        from app.brain.client import OpenAIChatClient

        self._client = OpenAIChatClient(
            base_url=GROQ_BASE_URL, api_key=api_key, model=model,
            timeout_seconds=timeout_seconds, transport=transport,
        )
        self.model = model
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    async def stream(self, turns: Sequence[Any]) -> AsyncIterator[str]:
        from app.brain.client import ChatMessage

        messages = []
        for turn in with_system(turns):
            item = _turn(turn)
            role = "assistant" if item.role in ("assistant", "model") else item.role
            messages.append(ChatMessage(role=role, content=item.text))
        # رد فاضي = نجرّب موديل تاني على نفس المفتاح قبل ما نقول للطالب فشلنا.
        models = [self.model] + [m for m in GROQ_FALLBACK_MODELS if m != self.model]
        for model in models:
            client = self._client
            if model != self.model:
                from app.brain.client import OpenAIChatClient

                client = OpenAIChatClient(
                    base_url=GROQ_BASE_URL, api_key=self._api_key, model=model,
                    timeout_seconds=self._timeout_seconds)
            produced = False
            async for piece in client.stream(messages):
                produced = True
                yield piece
            if produced:
                try:
                    from app.brain import turn_debug

                    turn_debug.note_model(model)
                except Exception:  # noqa: BLE001
                    pass
                return

    async def complete(self, turns: Sequence[Any]) -> str:
        pieces = []
        async for piece in self.stream(turns):
            pieces.append(piece)
        return "".join(pieces).strip()


class KiloProvider:
    """Kilo Gateway بلا مفتاح — متوافق مع OpenAI، فبيستخدم نفس العميل."""

    name = "kilo"

    def __init__(self, api_key: str = "", *,
                 model: str = KILO_DEFAULT_MODEL,
                 timeout_seconds: float = 60.0,
                 transport: httpx.AsyncBaseTransport | None = None):
        from app.brain.client import OpenAIChatClient

        # البوابة بلا مفتاح للموديلات المجانية، والعميل محتاج نص غير فاضي بس.
        self._client = OpenAIChatClient(
            base_url=KILO_BASE_URL, api_key=(api_key or ""), model=model,
            timeout_seconds=timeout_seconds, transport=transport,
        )
        self.model = model

    async def stream(self, turns: Sequence[Any]) -> AsyncIterator[str]:
        from app.brain.client import ChatMessage

        messages = []
        for turn in with_system(turns):
            item = _turn(turn)
            role = "assistant" if item.role in ("assistant", "model") else item.role
            messages.append(ChatMessage(role=role, content=item.text))
        async for piece in self._client.stream(messages):
            yield piece

    async def complete(self, turns: Sequence[Any]) -> str:
        pieces = []
        async for piece in self.stream(turns):
            pieces.append(piece)
        return "".join(pieces).strip()


class OvhProvider(KiloProvider):
    """OVHcloud AI Endpoints — متوافق مع OpenAI.

    اتقاس ١٦ ديسمبر ٢٠٢٦: `GET /models` بيرجع 403 (محتاج OAuth)، و
    `POST /chat/completions` بيرجع 429 rate limit من الـIP. يعني «بلا مفتاح»
    مش مضمون — عشان كده في السلسلة بعد كلاودفلير وقبل Kilo، والانتقال
    التلقائي بيلقطه لو رفض.
    """

    name = "ovh"

    def __init__(self, api_key: str = "ovh-free", *,
                 model: str = OVH_DEFAULT_MODEL,
                 timeout_seconds: float = 60.0,
                 transport: httpx.AsyncBaseTransport | None = None):
        super().__init__(api_key, model=model, timeout_seconds=timeout_seconds,
                         transport=transport)
        from app.brain.client import OpenAIChatClient

        self._client = OpenAIChatClient(
            base_url=OVH_BASE_URL, api_key=(api_key or "ovh-free"), model=model,
            timeout_seconds=timeout_seconds, transport=transport)


class HordeProvider(KiloProvider):
    """AI Horde — متوافق مع OpenAI بمفتاح مجهول 0000000000.

    اتقاس ١٦ ديسمبر ٢٠٢٦: 200 في ٤ ثواني ورد عربي، بس العمالة متطوعين
    (البرومبت ممكن يبان) — عشان كده آخر السلسلة قبل pollinations.
    """

    name = "horde"

    def __init__(self, api_key: str = HORDE_ANON_KEY, *,
                 model: str = HORDE_DEFAULT_MODEL,
                 timeout_seconds: float = 120.0,
                 transport: httpx.AsyncBaseTransport | None = None):
        super().__init__(api_key, model=model, timeout_seconds=timeout_seconds,
                         transport=transport)
        from app.brain.client import OpenAIChatClient

        self._client = OpenAIChatClient(
            base_url=HORDE_BASE_URL, api_key=(api_key or HORDE_ANON_KEY),
            model=model, timeout_seconds=timeout_seconds, transport=transport)


def from_env(environ: dict[str, str] | None = None,
             *, transport: httpx.AsyncBaseTransport | None = None) -> Any:
    """أول مزوّد متاح حسب المفاتيح الموجودة. مفيش مفتاح = استثناء مفهوم."""
    env = environ if environ is not None else os.environ
    gemini_key = str(env.get("KEMET_GEMINI_KEY") or "").strip()
    if gemini_key:
        return GeminiProvider(gemini_key,
                              model=str(env.get("KEMET_GEMINI_MODEL") or GEMINI_DEFAULT_MODEL),
                              transport=transport)
    groq_key = str(env.get("KEMET_GROQ_KEY") or env.get("KEMET_GROQ_API_KEY")
                   or env.get("GROQ_API_KEY") or "").strip()
    if groq_key:
        return GroqProvider(groq_key,
                            model=str(env.get("KEMET_GROQ_MODEL") or GROQ_DEFAULT_MODEL),
                            transport=transport)
    raise ProviderNotConfigured()


def available(environ: dict[str, str] | None = None) -> list[str]:
    """أسماء المزوّدين اللي عندهم مفتاح دلوقتي — للملخص والإعدادات."""
    env = environ if environ is not None else os.environ
    names = []
    if str(env.get("KEMET_GEMINI_KEY") or "").strip():
        names.append("gemini")
    if str(env.get("KEMET_GROQ_KEY") or env.get("KEMET_GROQ_API_KEY")
           or env.get("GROQ_API_KEY") or "").strip():
        names.append("groq")
    return names


class ProviderChatClient:
    """مزوّد بشكل عميل المحادثة الموجود، عشان `BrainService` يشتغل بيه.

    نفس الواجهة اللي `OpenAIChatClient` بيقدّمها: `complete(messages)` و
    `stream(messages)`. كده التوصيل بيبقى شفاف لباقي المسار.
    """

    def __init__(self, provider: Any):
        self.provider = provider
        self.model = getattr(provider, "model", "")

    @property
    def name(self) -> str:
        return getattr(self.provider, "name", "provider")

    async def complete(self, messages: Sequence[Any], **_kwargs) -> str:
        return await self.provider.complete(messages)

    async def stream(self, messages: Sequence[Any], **_kwargs) -> AsyncIterator[str]:
        async for piece in self.provider.stream(messages):
            yield piece


def client_from_env(environ: dict[str, str] | None = None) -> ProviderChatClient:
    """عميل محادثة جاهز من متغيرات البيئة، أو استثناء مفهوم."""
    return ProviderChatClient(from_env(environ))

# الـClassic API في Pollinations بيرد على طلب واحد في المرة لكل IP، ولو بعت
# طلب تاني وهو شغال بيرجّع 429 RATE_LIMITED. فبنقفل على مزوّد واحد في نفس
# اللحظة، ولو لسه جاله 429 بنستنى شوية ونعيد — بدل ما الرد يفشل ويقول
# «المزوّدين رفضوا» وهو كان محتاج بس يستنى ثانية.
_POLLINATIONS_LOCK: "asyncio.Lock | None" = None
POLLINATIONS_ATTEMPTS = 6
POLLINATIONS_WAIT_SECONDS = 2.0
# سقف زمني كلي للطلب: لو المزوّد وقع أو بقي بطيء، بنرجع خطأ واضح بدل ما نعلّق
# الطلب. «مش بيقف» أهم من «بينجح».
#
# الرقم اتوسّع من ٦٠ لـ٢٠٠ بعد ما اتقاس على المزوّد الحقيقي: النسخة المجانية
# بترد رد واحد كل ٤٥ ثانية لنفس الشبكة، فدور واحد بيحتاج أكتر من موديل واحد
# (مسودة + تحقق) لازم يستنى دورة كاملة. ٦٠ ثانية كانت بتقطع الدور قبل ما
# يستنى، فيظهر للمستخدم «المزوّد مشغول» وهو كان محتاج ٤٥ ثانية بس.
POLLINATIONS_TOTAL_SECONDS = 200.0
# نفس الرقم اللي المزوّد نفسه بيقوله في رسالة الرفض ("Retry after 45s")،
# بزيادة ثانية عشان الساعة تفرق بين الطلبين.
POLLINATIONS_FREE_LIMIT_SECONDS = 46.0


def _pollinations_lock() -> "asyncio.Lock":
    global _POLLINATIONS_LOCK
    if _POLLINATIONS_LOCK is None:
        _POLLINATIONS_LOCK = asyncio.Lock()
    return _POLLINATIONS_LOCK


def _is_rate_limited(exc: BaseException) -> bool:
    text = str(exc)
    return ("429" in text or "RATE_LIMITED" in text
            or "FREE_LIMIT" in text or "Free limit reached" in text)


def _is_free_limit(exc: BaseException) -> bool:
    """الحد المجاني: رد واحد كل ٤٥ ثانية — مش عطل، انتظار."""
    text = str(exc)
    return "FREE_LIMIT" in text or "Free limit reached" in text


def _is_model_alias_refused(exc: BaseException) -> bool:
    """مسار الـstream بيرفض الاسم المستعار اللي مسار الـcomplete بيقبله.

    اتشاف على المزوّد الحقيقي: نفس الطلب بـ"openai-fast" بيرجع ٢٠٠ على
    /openai، وبيرجع ٤٠٠ "Invalid model or alias" لو فيه "stream": true،
    لأن مسار البث بيترجم الاسم لاسم نشر قديم على Azure. الحل: نكمّل على
    المسار اللي شغال بدل ما الرد يفشل.
    """
    return (getattr(exc, "status_code", None) == 400
            and "Invalid model or alias" in str(exc))


class PollinationsProvider:
    """Pollinations: مزوّد بلا مفتاح ولا تسجيل — متحقق منه بطلب حقيقي.

    بيرد على شكل OpenAI المتوافق، فبنستخدم عميل المحادثة نفسه بمفتاح شكلي
    (الخدمة مش بتطلبه). ده اللي بيخلي كيميت يرد من غير ما أحمد يحط مفتاح.
    """

    name = "pollinations"

    def __init__(self, api_key: str = "anonymous", *, model: str = "openai-fast",
                 timeout_seconds: float = 30.0, max_tokens: int = 700,
                 transport: httpx.AsyncBaseTransport | None = None):
        from app.brain.client import OpenAIChatClient

        self.model = model
        self._client = OpenAIChatClient(
            base_url="https://text.pollinations.ai/openai",
            api_key=api_key or "anonymous", model=model,
            timeout_seconds=timeout_seconds, max_tokens=max_tokens,
            transport=transport,
        )

    @staticmethod
    def _messages(turns: Sequence[Any]) -> list:
        from app.brain.client import ChatMessage

        messages = []
        for turn in with_system(turns):
            item = _turn(turn)
            role = "assistant" if item.role in ("assistant", "model") else item.role
            messages.append(ChatMessage(role=role, content=item.text))
        return messages

    async def stream(self, turns: Sequence[Any]) -> AsyncIterator[str]:
        # طلب واحد في المرة (الخدمة كده)، وإعادة محاولة عند 429 بدل الفشل.
        messages = self._messages(turns)
        deadline = time.monotonic() + POLLINATIONS_TOTAL_SECONDS
        async with _pollinations_lock():
            for attempt in range(1, POLLINATIONS_ATTEMPTS + 1):
                if time.monotonic() > deadline:
                    from app.brain.client import BrainError

                    raise BrainError(
                        "المزوّد المجاني مشغول أكتر من " +
                        str(int(POLLINATIONS_TOTAL_SECONDS)) + " ثانية — جرّب تاني بعد شوية.")
                delivered = False
                try:
                    async for piece in self._client.stream(messages):
                        delivered = True
                        yield piece
                    return
                except Exception as exc:  # noqa: BLE001 — بنشوف نوعه تحت
                    if not delivered and _is_model_alias_refused(exc):
                        # الاسم مرفوض عند المزوّد: عطل، مش زحمة. القاطع بيتقفل
                        # بعد مرتين، والمزوّد يخرج من السلسلة لحد ما يتفتح.
                        try:
                            from app import circuit_breaker as _cb

                            _cb.record_refusal("pollinations", self.model)
                        except Exception:  # noqa: BLE001 — التسجيل مايكسرش الرد
                            pass
                        # مسار البث مكسور عند المزوّد للاسم ده، والمسار العادي
                        # بيرد. بنجيب الرد كامل ونسلّمه مرة واحدة، فالمستخدم
                        # بياخد إجابة بدل رسالة خطأ.
                        while True:
                            try:
                                text = await self._client.complete(messages)
                                break
                            except Exception as inner:  # noqa: BLE001
                                if (not _is_free_limit(inner)
                                        or time.monotonic() > deadline):
                                    raise
                                await asyncio.sleep(POLLINATIONS_FREE_LIMIT_SECONDS)
                        if text:
                            yield text
                        return
                    if not delivered and attempt == POLLINATIONS_ATTEMPTS:
                        # المسار المتدفق بيسيب مكانه مشغول عند المزوّد ويفضل
                        # يرد ٤٢٩، بينما المسار العادي بيرد في نفس اللحظة
                        # (اتقاس: ٤٢٩ على stream و٢٠٠ على /openai في نفس
                        # الثانية). فآخر محاولة بتروح للمسار اللي شغال، عشان
                        # الطالب ياخد إجابة بدل «المزوّدين رفضوا».
                        try:
                            text = await self._client.complete(messages)
                        except Exception:  # noqa: BLE001 — نرجّع الخطأ الأصلي
                            raise exc
                        if text:
                            yield text
                        return
                    if (delivered or not _is_rate_limited(exc)):
                        raise
                    if _is_free_limit(exc):
                        # الحد المجاني مش تراكمي: استنى الدورة كاملة.
                        await asyncio.sleep(POLLINATIONS_FREE_LIMIT_SECONDS)
                        continue
                    # 2/4/8/12/16 ثانية: الخدمة بترفض لما الطلب اللي قبلنا لسه
                    # شغال، فالانتظار المتزايد أرخص من فشل المستخدم.
                    await asyncio.sleep(min(POLLINATIONS_WAIT_SECONDS * (2 ** (attempt - 1)), 16.0))

    async def complete(self, turns: Sequence[Any]) -> str:
        pieces = []
        async for piece in self.stream(turns):
            pieces.append(piece)
        return "".join(pieces).strip()


# ── Cloudflare Workers AI ────────────────────────────────────────────────────
# مزوّد بمفتاح مجاني على حساب صاحب الحساب. اتقاس حي في ١٦ ديسمبر ٢٠٢٦:
# استقبل نفس نص كيميت العربي اللي Pollinations بيرفضه ورد عربي كامل،
# والحصة ١٠٬٠٠٠ نيورون في اليوم من توثيق كلاودفلير.
CF_AI_URL = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
CF_ACCOUNT_NAMES = ("CLOUDFLARE_ACCOUNT_ID", "KEMET_CF_ACCOUNT_ID",
                    "KEMET_IMAGE_CF_ACCOUNT_ID")
CF_TOKEN_NAMES = ("CLOUDFLARE_API_TOKEN", "KEMET_CF_TOKEN",
                  "KEMET_IMAGE_CF_TOKEN")
CF_DEFAULT_MODEL = (os.environ.get("KEMET_CF_MODEL")
                     or "@cf/meta/llama-3.1-8b-instruct-fp8-fast")
# موديل احتياطي: بيتسأل لو الأساسي رجّع فاضي بعد ما وسّعنا الميزانية
# (اتقاس ١٦ ديسمبر ٢٠٢٦ على «أنواع العصبات» — qwen بيرجع content فاضي).
CF_FALLBACK_MODEL = "@cf/qwen/qwen3.8-27b"

# عدّاد طلبات كلاودفلير: الدور الواحد بيعمل كام طلب فعلي؟ (الحصة بتتحرق
# في الخرج × عدد الطلبات، مش في الإدخال لوحده — ١٦ ديسمبر ٢٠٢٦)
_CF_REQUESTS = {"count": 0}


def cloudflare_requests() -> int:
    return _CF_REQUESTS["count"]


def reset_cloudflare_requests() -> None:
    _CF_REQUESTS["count"] = 0


def cf_sse_text(line: str | None) -> str | None:
    """SSE بتاع Workers AI: `data: {"response":"..."}` — مش شكل OpenAI."""
    raw = str(line or "").strip()
    if not raw or raw.startswith(":"):
        return None
    if raw.startswith("data:"):
        raw = raw[5:].strip()
    if not raw or raw == "[DONE]":
        return None
    try:
        import json as _json

        frame = _json.loads(raw)
    except ValueError:
        return None
    if isinstance(frame, dict):
        # الشكل القديم: {"response": "..."}
        value = frame.get("response")
        if isinstance(value, str) and value:
            return value
        # الشكل المتوافق مع OpenAI (اللي qwen3.8-27b بيرجّعه فعلًا، اتقاس
        # ١٦ ديسمبر ٢٠٢٦): {"choices":[{"delta":{"content":"..."}}]}
        for choice in frame.get("choices") or []:
            if not isinstance(choice, dict):
                continue
            delta = choice.get("delta") or {}
            if isinstance(delta, dict):
                piece = delta.get("content")
                if isinstance(piece, str) and piece:
                    return piece
    return None


def cloudflare_account_id(environ: dict[str, str] | None = None) -> str:
    env = environ if environ is not None else os.environ
    for name in CF_ACCOUNT_NAMES:
        value = str(env.get(name) or "").strip()
        if value:
            return value
    return ""


class CloudflareProvider:
    """Workers AI عبر REST. بيرد على شكل SSE لو طلبنا stream، وإلا JSON."""

    name = "cloudflare"

    def __init__(self, api_token: str, account_id: str = "",
                 *, model: str = CF_DEFAULT_MODEL,
                 timeout_seconds: float = 60.0, max_tokens: int = 1800,
                 fallback_models: Sequence[str] | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        account = account_id or cloudflare_account_id()
        if not account or not str(api_token or "").strip():
            raise ProviderNotConfigured(
                "كلاودفلير محتاج CLOUDFLARE_ACCOUNT_ID و CLOUDFLARE_API_TOKEN.")
        self.account = account
        self.model = model
        self.api_token = str(api_token).strip()
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        if fallback_models is None:
            raw = str(os.environ.get("KEMET_CF_FALLBACK_MODEL") or CF_FALLBACK_MODEL)
            fallback_models = [m.strip() for m in raw.split(",") if m.strip()]
        self.fallback_models = list(fallback_models)
        self.transport = transport

    @property
    def url(self) -> str:
        return CF_AI_URL.format(account=self.account, model=self.model)

    @staticmethod
    def _messages(turns: Sequence[Any]) -> list[dict]:
        """رسائل Workers AI: كل الـsystem الأول، وبعدها الباقي بترتيبه.

        اتقاس ١٦ ديسمبر ٢٠٢٦: كلاودفلير بيرفض الطلب بـ400
        "System message must be at the beginning" لو رسالة system جت بعد
        رسالة مستخدم — وكيميت بيحط تعليمات في نص المحادثة.
        """
        system: list[str] = []
        rest: list[dict] = []
        for turn in with_system(turns):
            item = _turn(turn)
            role = "assistant" if item.role in ("assistant", "model") else item.role
            if role == "system":
                text = str(item.text or "").strip()
                if text:
                    system.append(text)
                continue
            rest.append({"role": role, "content": item.text})
        # رسالة system واحدة بس في الأول: كلاودفلير بيرفض أي system تانية
        # (400 "System message must be at the beginning" حتى لو التلاتة
        # ورا بعض في الأول — اتقاس ١٦ ديسمبر ٢٠٢٦).
        if not system:
            return rest
        return [{"role": "system", "content": "\n\n".join(system)}] + rest

    def _payload(self, messages, stream: bool, max_tokens: int | None = None) -> dict:
        payload: dict[str, Any] = {
            "messages": messages,
            "max_tokens": int(max_tokens or self.max_tokens)}
        if stream:
            payload["stream"] = True
        return payload

    async def stream(self, turns: Sequence[Any], escalate: bool = False
                     ) -> AsyncIterator[str]:
        from app.brain.client import BrainError

        messages = self._messages(turns)
        # موديل الدور: العادي على الأرخص، والصعب (حساب/كود/استدلال) على qwen.
        from app.brain import model_choice

        last_user = next((str(m.get("content") or "") for m in reversed(messages)
                          if m.get("role") == "user"), "")
        model = model_choice.pick(last_user) if not escalate else self.model
        url = CF_AI_URL.format(account=self.account, model=model)
        if os.environ.get("KEMET_DEBUG_ENTRIES"):
            print("CF_ROLES " + str([m["role"] for m in messages]), flush=True)
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds,
                                         transport=self.transport) as client:
                async with client.stream(
                        "POST", url, json=self._payload(messages, True),
                        headers={"Authorization": f"Bearer {self.api_token}",
                                 "Content-Type": "application/json"}) as response:
                    if response.status_code >= 400:
                        body = (await response.aread()).decode("utf-8", "ignore")
                        raise BrainError(
                            "كلاودفلير رفض الطلب: " + body[:300],
                            status_code=response.status_code)
                    delivered = False
                    async for line in response.aiter_lines():
                        piece = cf_sse_text(line)
                        if not piece:
                            continue
                        delivered = True
                        yield piece
                    if delivered:
                        return
        except httpx.TimeoutException as exc:
            raise BrainError("كلاودفلير ماردّش قبل المهلة.") from exc
        except httpx.HTTPError as exc:
            raise BrainError("مش قادر أوصل لكلاودفلير.") from exc
        # مش SSE؟ (بعض الموديلات بترجّع JSON كامل): بنقراه وننزّله مرة واحدة.
        # qwen3.8-27b بيرجّع `reasoning` الأول؛ لو الميزانية خلصت في التفكير
        # بيرجع content فاضي — بنسأل تاني بميزانية أكبر بدل ما نقول «رد فاضي».
        text = await self._plain(messages, max_tokens=self.max_tokens, model=model)
        if text:
            yield text
            return
        if not escalate:
            # طلب واحد لكل دور: مفيش تصعيد تلقائي (الحصة بتتحرق في الخرج).
            return
        text = await self._plain(messages, max_tokens=self.max_tokens * 2, model=model)
        if text:
            yield text
            return
        # لسه فاضي؟ بنسأل موديل تاني قبل ما نقول «مش قادر».
        for model in self.fallback_models:
            if model == self.model:
                continue
            text = await self._plain(messages, max_tokens=self.max_tokens, model=model)
            if text:
                yield text
                return

    async def _plain(self, messages, max_tokens: int | None = None,
                     model: str | None = None) -> str:
        from app.brain.client import BrainError

        _CF_REQUESTS["count"] += 1
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds,
                                         transport=self.transport) as client:
                response = await client.post(
                    CF_AI_URL.format(account=self.account, model=model or self.model),
                    json=self._payload(messages, False, max_tokens),
                    headers={"Authorization": f"Bearer {self.api_token}",
                             "Content-Type": "application/json"})
        except httpx.TimeoutException as exc:
            raise BrainError("كلاودفلير ماردّش قبل المهلة.") from exc
        except httpx.HTTPError as exc:
            raise BrainError("مش قادر أوصل لكلاودفلير.") from exc
        if response.status_code >= 400:
            raise BrainError("كلاودفلير رفض الطلب: " + response.text[:300],
                             status_code=response.status_code)
        try:
            data = response.json()
        except ValueError as exc:
            raise BrainError("كلاودفلير رجّع رد مش مفهوم.") from exc
        result = data.get("result") if isinstance(data, dict) else None
        if isinstance(result, dict):
            # شكل OpenAI (المقاس على qwen3.8-27b): choices[0].message.content
            for choice in result.get("choices") or []:
                if not isinstance(choice, dict):
                    continue
                message = choice.get("message") or {}
                if isinstance(message, dict):
                    value = message.get("content")
                    if isinstance(value, str) and value.strip():
                        return value.strip()
            for key in ("response", "text", "content"):
                value = result.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
        return ""

    async def complete(self, turns: Sequence[Any]) -> str:
        pieces = []
        async for piece in self.stream(turns):
            pieces.append(piece)
        return "".join(pieces).strip()


async def groq_model_ids(limit: int = 40) -> list[str]:
    """أسماء الموديلات المتاحة على مفتاح Groq الحالي.

    (١٦ ديسمبر ٢٠٢٦) الموديل الافتراضي `llama-3.3-70b-versatile` بقى
    «does not exist» عند المزوّد، وكل طلب بيرفض. الدالة دي بتقرأ القائمة من
    المزوّد نفسه عشان نختار اسم موجود بدل التخمين.
    """
    key = (os.environ.get("KEMET_GROQ_KEY")
           or os.environ.get("KEMET_GROQ_API_KEY")
           or os.environ.get("GROQ_API_KEY") or "").strip()
    if not key:
        return []
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(GROQ_BASE_URL + "/models",
                                    headers={"Authorization": f"Bearer {key}"})
            data = resp.json()
    except Exception:  # noqa: BLE001 — تشخيص بس
        return []
    items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    ids = sorted({str(item.get("id")) for item in items if isinstance(item, dict) and item.get("id")})
    return ids[:limit]
