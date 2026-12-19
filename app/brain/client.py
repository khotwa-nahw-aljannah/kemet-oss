"""OpenAI-compatible chat client.

The provider is chosen entirely by configuration, so the same code drives
Groq, Google AI Studio's OpenAI-compatible endpoint, or a local server that
speaks the same protocol. No provider SDK is imported: the tree stays on
httpx, exactly like the Telegram and WhatsApp adapters.

Configured from the environment:

    KEMET_LLM_BASE_URL   e.g. https://api.groq.com/openai/v1
    KEMET_LLM_MODEL      e.g. llama-3.3-70b-versatile
    KEMET_LLM_API_KEY    the provider key

The client appends /chat/completions to the base URL.
"""

from __future__ import annotations

import json
import logging
import os

from dataclasses import dataclass
from collections.abc import AsyncIterator
from typing import Any, Sequence

import asyncio
import re
import time

import httpx

from app import redact

# Provider error bodies can be long; keep the stored message readable and
# never include request headers (the bearer token lives there).
MAX_ERROR_BODY_CHARACTERS = 300


TRUNCATED = "truncated"
EMPTY_REPLY = "The model returned an empty reply."


class BrainNotConfigured(Exception):
    """The brain was asked to think without a base URL, model or key."""


def _retry_after_header(raw) -> float | None:
    """Retry-After ممكن يكون ثواني أو تاريخ HTTP — بنحوّله لثواني، وغير كده None.

    الاسم منفصل عن `_retry_after_seconds` (اللي بتحسب مدة الانتظار قبل إعادة
    المحاولة). الاتنين اتسموا نفس الاسم مرة، والتاني كان بيغطّي الأول فكل
    استدعاء للهيدر كان بيرمي TypeError ويسقّط كل ردود الموديل.
    """
    if raw is None:
        return None
    text = str(raw).strip()
    try:
        value = float(text)
    except ValueError:
        return None
    if value <= 0:
        return None
    # سقف ساعة: Retry-After ضخم من مزوّد مايقفلش الخدمة لباقي اليوم.
    return min(value, 3600.0)


class BrainError(Exception):
    """The provider could not be reached or answered with an error."""

    def __init__(self, message: str, *, status_code: int | None = None,
                 retry_after: float | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


logger = logging.getLogger(__name__)

# أقصى انتظار جوه مزوّد واحد قبل ما نسيب السلسلة تجرب اللي بعده.
MAX_RATE_LIMIT_WAIT_SECONDS = 1.5
RATE_LIMIT_ATTEMPTS = 2
_RETRY_HINT = re.compile(r"try again in ([0-9.]+)\s*s", re.I)
_FREE_LIMIT_HINT = re.compile(r"retry after ([0-9.]+)\s*s", re.I)


def _is_free_limit(exc: BaseException) -> bool:
    text = str(exc)
    return "FREE_LIMIT" in text or "Free limit reached" in text


def free_limit_wait(message: str) -> float:
    """الحد المجاني بيقول «استنى ٤٥ ثانية»: بنستنى اللي قاله + ثانية."""
    match = _FREE_LIMIT_HINT.search(message or "")
    if match:
        try:
            return min(max(float(match.group(1)) + 1.0, 1.0), 90.0)
        except ValueError:
            pass
    return 46.0


# مسار البث عند المزوّد ممكن يكون هو نفسه مكسور: نفس الطلب بيرجع ٢٠٠ على
# المسار العادي، وبيرجع ٤٠٠ "Invalid model or alias" أو ٤٢٩ "previous request
# is still running" أو يقف لحد المهلة من غير ولا حرف لو الطلب فيه "stream".
# اتقاس على Pollinations في ١٦ ديسمبر ٢٠٢٦. بعد أول فشل بنسيب المسار ده
# نص ساعة ونسأل على المسار العادي (اللي بيرد في أقل من ثانية)، وبعدها بنجرّب
# البث تاني — لو المزوّد صلّحه بنرجع له لوحده.
STREAM_ROUTE_COOLDOWN_SECONDS = 1800.0
_STREAM_ROUTE_DEAD: dict[tuple[str, str], float] = {}


def _debug_payload(payload: dict[str, Any], route: str) -> None:
    """KEMET_DEBUG_PAYLOAD=1 بيطبع اللي بيتشحن فعلًا (من غير الرسائل)."""
    if not os.environ.get("KEMET_DEBUG_PAYLOAD"):
        return
    shape = {k: v for k, v in payload.items() if k != "messages"}
    shape["messages"] = len(payload.get("messages") or [])
    print("KEMET_PAYLOAD " + route + " " + json.dumps(shape, ensure_ascii=False),
          flush=True)
    if os.environ.get("KEMET_DUMP_PAYLOAD"):
        with open(os.environ["KEMET_DUMP_PAYLOAD"], "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)


def stream_route_dead(base_url: str, model: str) -> bool:
    return time.monotonic() < _STREAM_ROUTE_DEAD.get((base_url, model), 0.0)


def mark_stream_route_dead(base_url: str, model: str) -> None:
    _STREAM_ROUTE_DEAD[(base_url, model)] = (
        time.monotonic() + STREAM_ROUTE_COOLDOWN_SECONDS)


def _has_system(messages: Sequence["ChatMessage"]) -> bool:
    return any(getattr(message, "role", "") == "system" for message in messages)


def fold_system_into_user(messages: Sequence["ChatMessage"]) -> list["ChatMessage"]:
    """نفس المحادثة بلا رسالة system: نص السيستم بيتحط أول رسالة للمستخدم.

    Pollinations بيرفض أي طلب فيه role=system ويرجّع رسالة مضلّلة
    ("Invalid model or alias" لاسم الموديل الداخلي بتاعه) — اتقاس ١٦ ديسمبر
    ٢٠٢٦: نفس الطلب من غير system بيرجع ٢٠٠، ومعاها بيرجع ٤٠٠.
    """
    system_text = "\n\n".join(
        str(getattr(message, "content", "")).strip()
        for message in messages
        if getattr(message, "role", "") == "system"
        and str(getattr(message, "content", "")).strip())
    rest = [message for message in messages
            if getattr(message, "role", "") != "system"]
    if not rest:
        return [ChatMessage(role="user", content=system_text)] if system_text else []
    first = rest[0]
    head = str(getattr(first, "content", ""))
    merged = (system_text + "\n\n" + head).strip() if system_text else head
    return [ChatMessage(role=getattr(first, "role", "user"), content=merged)] + list(rest[1:])


def stream_route_refused(exc: BaseException) -> bool:
    """مسار البث نفسه هو المشكلة، مش الطلب — يستحق محاولة على المسار العادي.

    اتقاس على Pollinations الحقيقي: نفس الطلب بيرجع ٢٠٠ على /openai وبيرجع
    ٤٠٠ "Invalid model or alias" أو ٤٢٩ "previous request is still running"
    لو الطلب فيه "stream": true. الطالب لازم ياخد إجابة، فبنعيده مرة واحدة
    على المسار اللي شغال — بس لو ماوصلش ولا حرف (الرد اللي بدأ ميتعادش).
    """
    text = str(exc)
    status = getattr(exc, "status_code", None)
    # ٤٠٠ «Invalid model or alias» معناها إن المسار ده نفسه مابيعرفش الاسم،
    # فإعادة الطلب على المسار العادي هي الحل الوحيد. الـ٤٢٩ («الطلب اللي
    # قبله لسه شغال») مش داخلة هنا: دي زحمة، والتاني بيتحل بالانتظار في
    # طبقة المزوّد مش بإعادة الطلب على مسار تاني.
    if status == 400 and "Invalid model or alias" in text:
        return True
    if status == 429 and "previous request is still running" in text.lower():
        # المكان الوحيد عند المزوّد مشغول بالطلب المتدفق نفسه: المسار العادي
        # بيرد في نفس اللحظة (اتقاس: ٤٢٩ على stream و٢٠٠ على /openai).
        return True
    # مهلة والمسار لسه مابعتش ولا حرف: برضه مسار مكسور، مش رد بطيء. اتقاس
    # على Pollinations: طلب stream بيقف ٣٠ ثانية، ونفس الطلب على /openai
    # بيرد في ٠.٢ ثانية. من غير السقوط ده الطالب بياخد رسالة مهلة بدل إجابة.
    return text.strip() == "The model did not answer before the timeout."


def _retry_after_seconds(message: str, attempt: int) -> float:
    """How long to wait before asking again after a rate-limit refusal."""
    match = _RETRY_HINT.search(message or "")
    if match:
        try:
            return min(max(float(match.group(1)) + 0.5, 0.5), 30.0)
        except ValueError:
            pass
    return (2.0, 5.0, 10.0, 20.0)[min(attempt, 3)]


# A rate limit is metered in tokens, and max_tokens is part of what a request
# reserves. Asking for less on the retry is what lets the same request fit
# into what is left of the minute; the floor keeps the answer an answer.
SHRINK_FLOOR = 250


def shrunk_budget(max_tokens: int, attempt: int) -> int:
    """The output budget for retry `attempt`: halved each time, floored."""
    budget = int(max_tokens)
    for _ in range(max(0, int(attempt))):
        budget = max(SHRINK_FLOOR, budget // 2)
    return budget


@dataclass(frozen=True)
class ChatMessage:
    role: str
    # نص عادي، أو قايمة أجزاء لما تكون فيه صورة (شكل OpenAI المتوافق).
    content: str | list

    def as_payload(self) -> dict:
        return {"role": self.role, "content": self.content}


def _short_body(response: httpx.Response) -> str:
    try:
        text = response.text or ""
    except Exception:  # pragma: no cover - defensive
        return ""
    text = " ".join(text.split())
    if len(text) > MAX_ERROR_BODY_CHARACTERS:
        text = text[:MAX_ERROR_BODY_CHARACTERS] + "..."
    # An OpenAI-shaped 401 echoes the key it was given. This text becomes the
    # exception message and the exception message becomes a log line, so the
    # scrubbing has to happen here, at the one place the body is read.
    return redact.scrub(text)


def sse_text(line: str | None) -> str | None:
    """The text inside one server-sent-event line, or None.

    Only `data:` lines carry text. `[DONE]` ends the stream, a keep-alive
    comment starts with a colon, and a piece that is not JSON is dropped
    rather than guessed at.
    """
    if not line:
        return None
    body = line.strip()
    if not body or body.startswith(":"):
        return None
    if not body.startswith("data:"):
        return None
    payload = body[len("data:") :].strip()
    if not payload or payload == "[DONE]":
        return None
    try:
        data = json.loads(payload)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    choices = data.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        return None
    delta = choices[0].get("delta") or {}
    if isinstance(delta, dict):
        piece = delta.get("content")
        if isinstance(piece, str) and piece:
            return piece
    return None


def _extract_text(data: Any) -> str:
    """
    Read the reply out of a chat-completions response.

    Providers disagree on the shape of message.content: a plain string is
    usual, some return a list of typed parts. Both are accepted here so a
    compatible endpoint works without a code change.
    """
    if not isinstance(data, dict):
        return ""

    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""

    first = choices[0]
    if not isinstance(first, dict):
        return ""

    message = first.get("message")
    if not isinstance(message, dict):
        return ""

    content = message.get("content")
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
            elif isinstance(part, str):
                parts.append(part)
        return "".join(parts).strip()

    return ""


class OpenAIChatClient:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 25.0,
        max_tokens: int = 700,
        temperature: float = 0.4,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        base_url = (base_url or "").strip()
        api_key = (api_key or "").strip()
        model = (model or "").strip()

        # مفتاح فاضي = مزوّد مجهول الهوية (زي بوابة Kilo المجانية): بنبعت
        # الطلب بلا هيدر Authorization. (١٦ ديسمبر ٢٠٢٦ — كان بيرفض بـ
        # INVALID_TOKEN لأننا كنا بنبعت مفتاح شكلي.)
        if not base_url or not model:
            raise BrainNotConfigured(
                "KEMET_LLM_BASE_URL and KEMET_LLM_MODEL "
                "must all be set before the brain can draft."
            )

        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = float(timeout_seconds)
        self.max_tokens = int(max_tokens)
        self.temperature = float(temperature)
        # Injected in tests so no socket is ever opened.
        self.transport = transport

    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}/chat/completions"

    @property
    def _is_reasoning_model(self) -> bool:
        return "gpt-oss" in self.model.lower()

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float | None = None,
    ) -> str:
        """Ask for a reply; if the provider refuses the system role, ask again
        with that text folded into the first user turn."""
        try:
            return await self._complete_once(messages, temperature=temperature)
        except BrainError as exc:
            if not (stream_route_refused(exc) and _has_system(messages)):
                raise
            logger.info("provider refused the system role, folding it into the user turn")
            return await self._complete_once(
                fold_system_into_user(messages), temperature=temperature)

    async def _complete_once(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float | None = None,
    ) -> str:
        """Ask for a reply. A reasoning model can spend the whole token
        budget thinking and return nothing; in that case ask once more with
        a bigger budget instead of failing the draft.

        `temperature` overrides the client's own for one call. A yes/no
        check that decides whether a bank item answers a question must not
        sample: the same question has to give the same verdict every time.
        """
        payload = {
            "model": self.model,
            "messages": [message.as_payload() for message in messages],
            "max_tokens": self.max_tokens,
            "temperature": (
                self.temperature if temperature is None else float(temperature)
            ),
        }
        if self._is_reasoning_model:
            payload["reasoning_effort"] = "low"

        # A free tier limit is per minute, so a burst of his messages hits it
        # within seconds. Waiting and asking again answers all of them; giving
        # up would be silence in his chat, which is the worst outcome here.
        for attempt in range(RATE_LIMIT_ATTEMPTS):
            try:
                return await self._send(payload)
            except BrainError as exc:
                # ٤٠٢ FREE_LIMIT زي ٤٢٩ بالظبط: «استنى ٤٥ ثانية» مش عطل.
                # المزوّد المجاني بيرجّع الاتنين، ومن غير المعاملة دي الدور
                # بيموت بعد ما مسار البث يترفض والمسار العادي يلاقي الحد.
                if ((exc.status_code == 429 or _is_free_limit(exc))
                        and attempt + 1 < RATE_LIMIT_ATTEMPTS):
                    wait = (free_limit_wait(str(exc)) if _is_free_limit(exc)
                            else _retry_after_seconds(str(exc), attempt))
                    # Under pressure the budget is what makes the request
                    # fit: the retry asks for less output rather than the
                    # same amount again.
                    payload["max_tokens"] = shrunk_budget(
                        self.max_tokens, attempt + 1
                    )
                    # سلسلة المزوّدين بقت هي الخطة ب، فمش معقول نستنى ١٠
                    # ثواني على مزوّد قال «استنى» بدل ما نجرب اللي بعده.
                    # (١٨ ديسمبر ٢٠٢٦)
                    wait = min(wait, MAX_RATE_LIMIT_WAIT_SECONDS)
                    logger.info(
                        "model rate limited, retrying in %.1fs (attempt %d)",
                        wait,
                        attempt + 1,
                    )
                    await asyncio.sleep(wait)
                    continue
                if exc.status_code == 400 and "reasoning_effort" in payload:
                    # The provider does not know the option: retry without it.
                    payload.pop("reasoning_effort")
                    return await self._send(payload)
                if str(exc) == EMPTY_REPLY:
                    payload["max_tokens"] = min(self.max_tokens * 4, 4000)
                    return await self._send(payload)
                if str(exc) == TRUNCATED:
                    # A cut-off reply is asked again with room to finish, and
                    # never sent as if it were complete.
                    payload["max_tokens"] = min(self.max_tokens * 4, 4000)
                    return await self._send(payload)
                raise
        raise BrainError("The model stayed rate limited.")

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        """Yield the reply as it arrives.

        Two rescues, both only when not one character arrived: a refused
        stream route falls back to the plain route, and a provider that
        refuses the system role gets the same conversation with that text
        folded into the first user turn. A stream that started is never
        buffered or replayed.
        """
        variants: list[Sequence[ChatMessage]] = [messages]
        if _has_system(messages):
            variants.append(fold_system_into_user(messages))
        last: BrainError | None = None
        for position, variant in enumerate(variants):
            if not stream_route_dead(self.base_url, self.model):
                delivered = False
                try:
                    async for piece in self._stream_once(variant, temperature=temperature):
                        delivered = True
                        yield piece
                    return
                except BrainError as exc:
                    if delivered:
                        raise
                    if not stream_route_refused(exc):
                        raise
                    logger.info("stream route refused (%s), trying the plain route",
                                getattr(exc, "status_code", "?"))
                    mark_stream_route_dead(self.base_url, self.model)
                    last = exc
            try:
                text = await self._complete_once(variant, temperature=temperature)
            except BrainError as exc:
                last = exc
                if position + 1 < len(variants) and stream_route_refused(exc):
                    logger.info("plain route refused too, folding the system turn")
                    continue
                raise
            if text:
                yield text
            return
        if last is not None:
            raise last

    async def _stream_once(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        """One streaming request. Raises BrainError; `stream` decides what a
        broken stream means for the caller.
        """
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [message.as_payload() for message in messages],
            "stream": True,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        elif self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.max_tokens:
            payload["max_tokens"] = self.max_tokens

        _debug_payload(payload, "stream")
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                async with client.stream(
                    "POST",
                    self.endpoint,
                    json=payload,
                    headers=self._headers(),
                ) as response:
                    if response.status_code >= 400:
                        body = (await response.aread()).decode("utf-8", "ignore")
                        raise BrainError(
                            "The model endpoint refused the request: "
                            + body[:500],
                            status_code=response.status_code,
                            retry_after=_retry_after_header(
                                response.headers.get("retry-after")),
                        )
                    async for line in response.aiter_lines():
                        piece = sse_text(line)
                        if piece:
                            yield piece
        except httpx.TimeoutException as exc:
            raise BrainError(
                "The model did not answer before the timeout."
            ) from exc
        except httpx.HTTPError as exc:
            raise BrainError(
                "The model endpoint could not be reached "
                f"({type(exc).__name__})."
            ) from exc

    async def _send(self, payload: dict[str, Any]) -> str:
        _debug_payload(payload, "plain")

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                # مفتاح فاضي = مزوّد مجهول الهوية: مفيش هيدر Authorization
                # خالص. إرسال «Bearer » بمسافة فاضية بيرمي LocalProtocolError
                # من httpx، فالطلب كله بيفشل قبل ما يخرج. (١٨ ديسمبر ٢٠٢٦ —
                # كان بيوقّع كل مزوّد بلا مفتاح في مسار الموديل بالاسم.)
                headers = {"Content-Type": "application/json"}
                if str(self.api_key or "").strip():
                    headers["Authorization"] = f"Bearer {self.api_key}"
                response = await client.post(
                    self.endpoint,
                    json=payload,
                    headers=headers,
                )
        except httpx.TimeoutException as exc:
            raise BrainError(
                "The model did not answer before the timeout."
            ) from exc
        except httpx.HTTPError as exc:
            raise BrainError(
                "The model endpoint could not be reached "
                f"({type(exc).__name__})."
            ) from exc

        if response.status_code >= 400:
            raise BrainError(
                "The model endpoint refused the request: "
                + _short_body(response),
                status_code=response.status_code,
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise BrainError(
                "The model endpoint returned a body that is not JSON."
            ) from exc

        # مزوّد بيرد ٢٠٠ بجسم خطأ: {"success":false,"error":{...}}. قبل كده
        # النص ده كان بيوصل للطالب كأنه رد. (١٧ ديسمبر ٢٠٢٦.)
        if isinstance(data, dict) and (data.get("error") or data.get("success") is False):
            raise BrainError(
                "المزوّد رفض الطلب — مش هنعرض نص رفضه للطالب.",
                status_code=400,
            )

        choice = (data.get("choices") or [{}])[0] if isinstance(data, dict) else {}
        if isinstance(choice, dict) and choice.get("finish_reason") == "length":
            # The provider stopped at the token budget: what came back is a
            # cut-off sentence, and sending it would look like an answer.
            raise BrainError(TRUNCATED)

        text = _extract_text(data)
        if not text:
            raise BrainError(EMPTY_REPLY)

        return text
