"""الرؤية: الصورة تتبعت للموديل اللي بيشوف، مش تتقال إنها اتقرت وهي مااتقرتش.

الحقائق اللي البند ده مبني عليها (اتأكدت من صفحات المزوّدين نفسها، ١٤ ديسمبر ٢٠٢٦):

- **Pollinations (المزوّد المجاني بلا مفتاح) نص بس.** صفحة الـAPI بتاعته
  (`APIDOCS.md`) بتتكلم عن توليد صور، ومفيش فيها إدخال صورة للموديل. فالصور
  مش بتروح له.
- **Gemini 4 Hydrogen** مجاني على الطبقة المجانية (صفحة الأسعار: input/output
  "Free of charge")، وصفحة `image-understanding` بتستخدمه هو نفسه كمثال،
  وصفحة `openai` بتورّي إدخال الصورة على نقطة التوافق OpenAI
  (`v1beta/openai/chat/completions`) بشكل
  `{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,…"}}`.
  وده بالظبط الـbase_url والـmodel الموجودين في `model_registry`.

يعني: الصورة بتروح لمزوّد **عنده مفتاح** (جيميناي). لو المفتاح مش متظبّط،
الدالة بترجّع `None` والمسار القديم بيفضل زي ما هو — السطر الصريح «مفيش نص
مقروء» بدل إحساس كاذب إننا شفنا الصورة.

١٨ ديسمبر ٢٠٢٦ — قراءة صفحة الموديل نفسها على كلاودفلير غيّرت المسار:
`@cf/moondream/moondream3.1-9B-A2B` موديل **صورة→نص** بمهمة أصلية على
`/ai/run/<model>` بجسم `{task, image, question, max_tokens}`، ومش موديل شات.
الكود القديم كان بيبني `.../ai/v1/chat/completions` وبعدين العميل العام
بيزوّد `/chat/completions` تاني، فالعنوان يطلع مكرر ومفيش صورة بتوصل.
صفحة توافق OpenAI عند كلاودفلير نفسها بتقول إن التوافق للتوليد النصي.
نيورون الموديل مش منشور في جدول الأسعار (الأسعار بالدولار: ٠٫٣٠ دولار لكل
مليون توكن إدخال)، فسعة الحصة المجانية تقدير مش رقم مقروء.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import re

import httpx

logger = logging.getLogger(__name__)
from typing import Iterable, Sequence

# مرشّحو الرؤية بالترتيب. (١٧ ديسمبر ٢٠٢٦ — تحقّق حي من صفحات جروق نفسها:
# موديلي الرؤية عندهم اتشالوا — `llama-4-maverick-17b-128e-instruct`
# إيقاف ٢٠٢٦-٠٣-٠٩ و`llama-4-scout-17b-16e-instruct` إيقاف ٢٠٢٦-٠٧-١٧،
# والطلب الحي رجّع `model_not_found`؛ فجروق مابقاش فيه رؤية خالص.
# كلاودفلير: moondream3.1 صورة→نص ومابيطلبش موافقة ترخيص (llama-3.2-vision
# بيطلب «agree» على حساب صاحب الحساب، وده مش قراري). جيميناي آخر واحد
# لأن حصته المجانية بتخلص بسرعة.)
VISION_CANDIDATES = (
    ("cloudflare", "@cf/moondream/moondream3.1-9B-A2B"),
    ("gemini", "gemini-4-hydrogen"),
)
# للتوافق مع الكود اللي بيقرا الخريطة دي.
VISION_MODELS = {key: model for key, model in VISION_CANDIDATES}

# مسار الشات بيبث، فأول كلمة بتوصل بسرعة. مسار Moondream الأصلي مش بيبث:
# الرد كله بييجي في رد واحد، فمهلته أطول شوية وإلا الصفحة المكتوبة بتقطع.
PER_PROVIDER_SECONDS = 9.0
NATIVE_SECONDS = 10.0
# الخطوات التلاتة (ترجمة + وصف + صياغة) ليها سقف واحد للدور كله.
NATIVE_TOTAL_SECONDS = 22.0
MAX_VISUAL_OUTPUT = 400
MAX_IMAGES = 3
MAX_IMAGE_BYTES = 4 * 1024 * 1024
SUPPORTED_MIME = ("image/jpeg", "image/png", "image/webp", "image/heic", "image/heif")


def vision_routes() -> list[dict]:
    """مسارات الرؤية المتاحة بالترتيب: {entry, model, base_url}."""
    from app import model_registry

    routes: list[dict] = []
    for key, model in VISION_CANDIDATES:
        entry = next((item for item in model_registry.ENTRIES
                      if item.key == key and item.available), None)
        if entry is None:
            continue
        base = str(entry.base_url or "")
        if key == "cloudflare":
            from app.providers import cloudflare_account_id

            account = cloudflare_account_id()
            if not re.fullmatch(r"[A-Za-z0-9_-]+", account):
                continue
            # Moondream is an image-to-text task, not a chat model. The
            # generic client would append /chat/completions again and send
            # a messages payload the model's native endpoint does not take.
            url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
            routes.append({"entry": entry, "model": model, "url": url, "protocol": "workers-ai-image"})
        else:
            routes.append({"entry": entry, "model": model, "base_url": base, "protocol": "chat"})
    return routes


def available_entry():
    """أول مزوّد بيشوف الصور ومفتاحه موجود، أو None."""
    routes = vision_routes()
    return routes[0]["entry"] if routes else None


def _route_for(entry) -> dict | None:
    for route in vision_routes():
        if route["entry"].key == getattr(entry, "key", ""):
            return route
    return None


def _model_for(entry) -> str:
    route = _route_for(entry)
    return (route or {}).get("model") or VISION_MODELS.get(
        getattr(entry, "key", ""), "") or getattr(entry, "model", "")


def data_url(mime_type: str, data: bytes) -> str:
    kind = (mime_type or "").strip().lower() or "image/jpeg"
    return f"data:{kind};base64,{base64.b64encode(data).decode('ascii')}"


def usable_images(images: Iterable[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    """الصور اللي ينفع تتبعت: نوع مدعوم وحجم معقول، وبحد أقصى `MAX_IMAGES`."""
    out: list[tuple[str, bytes]] = []
    for mime_type, data in images:
        if not data:
            continue
        if (mime_type or "").strip().lower() not in SUPPORTED_MIME:
            continue
        if len(data) > MAX_IMAGE_BYTES:
            continue
        out.append((mime_type, data))
        if len(out) >= MAX_IMAGES:
            break
    return out


_MEMORY_USED: dict[str, int] = {}


def memory_cap() -> int:
    """سقف محلي لقراءة الصور لما مفيش دفتر حصص في قاعدة البيانات."""
    try:
        value = int(os.environ.get("KEMET_VISION_DAILY_CAP", "") or 40)
    except ValueError:
        return 40
    return max(0, min(200, value))


async def memory_reserve(entry) -> bool:
    """حاجز داخل العملية: مسار مافيهوش session لسه ماياخدش قراءات بلا حد."""
    import datetime as _date

    day = _date.date.today().isoformat()
    key = f"{day}:{getattr(entry, 'key', '?')}"
    used = _MEMORY_USED.get(key, 0)
    if used >= memory_cap():
        return False
    _MEMORY_USED[key] = used + 1
    return True


def messages_for(question: str, images: Sequence[tuple[str, bytes]]) -> list:
    """رسالة واحدة للموديل: السؤال نص + الصور أجزاء، بالشكل اللي جوجل بتوثّقه."""
    from app.brain.client import ChatMessage

    content: list[dict] = [{"type": "text", "text": question.strip()}]
    for mime_type, data in images:
        content.append({"type": "image_url",
                        "image_url": {"url": data_url(mime_type, data)}})
    return [ChatMessage(role="user", content=content)]


def _answer_field(node: object) -> tuple[str, str] | None:
    """`answer` لمهمة query و`caption` لمهمة caption — مش حقول موديلات النص."""
    if not isinstance(node, dict):
        return None
    for field in ("answer", "caption"):
        value = node.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip(), field
    return None


def _native_answer(raw: object) -> tuple[str, str]:
    """(الإجابة، المسار اللي اتقرات منه) من رد `/ai/run`.

    الشكل الموثّق غلاف `{result, success, errors, result_info}` ومخرَج الموديل
    جواه؛ والرد الحي قاس إن جوه `result` كمان `result` و`usage`. فبنقبل
    مستويين بس وبنسجّل المسار اللي جاب الإجابة، وما بنقراش `response` ولا
    `text` ولا `output` (دول بتوع موديلات النص).
    """
    if not isinstance(raw, dict):
        return "", ""
    nodes: list[dict] = [raw]
    first = raw.get("result")
    if isinstance(first, dict):
        nodes.append(first)
        second = first.get("result")
        if isinstance(second, dict):
            nodes.append(second)
    for depth, node in enumerate(nodes):
        hit = _answer_field(node)
        if hit:
            answer, field = hit
            return answer, ".".join(["result"] * depth + [field])
    return "", ""


class _CloudflareImageClient:
    def __init__(self, url: str, key: str, transport=None):
        self.url = url
        self.key = key
        self.transport = transport

    async def stream(self, messages):
        from app.brain.client import BrainError

        if not self.key:
            raise BrainError("vision credential unavailable")
        text, photo = [], []
        for message in messages:
            if isinstance(message.content, str):
                text.append(message.content)
                continue
            for item in message.content:
                if item["type"] == "text":
                    text.append(str(item["text"]))
                elif item["type"] == "image_url":
                    photo.append(item["image_url"]["url"])
        if len(photo) != 1:
            raise BrainError("native visual query requires exactly one image")
        payload = {
            "task": "query", "image": photo[0], "question": "\n".join(text),
            "reasoning": False, "temperature": 0, "max_tokens": MAX_VISUAL_OUTPUT,
            "stream": False,
        }
        async with httpx.AsyncClient(transport=self.transport, timeout=NATIVE_SECONDS) as client:
            response = await client.post(self.url, json=payload,
                                         headers={"Authorization": "Bearer " + self.key})
        if response.status_code != 200:
            # ما بنمررش جسم الرد للمحادثة: ممكن يكون فيه بيانات الحساب.
            raise BrainError(f"Workers AI HTTP {response.status_code}",
                             status_code=response.status_code)
        raw = response.json()
        if isinstance(raw, dict) and raw.get("success") is False:
            # سبب الرفض من عند كلاودفلير نفسها، مقطوع، عشان نعرف نظبّط الطلب.
            first = (raw.get("errors") or [{}])[0]
            code = first.get("code") if isinstance(first, dict) else ""
            message = str((first.get("message") if isinstance(first, dict) else "") or "")[:120]
            raise BrainError(f"Workers AI refused the request {code} {message}".strip())
        if not isinstance(raw, dict):
            raise BrainError("native visual answer was not an object")
        answer, path = _native_answer(raw)
        for node in (raw, raw.get("result"),
                     (raw.get("result") or {}).get("result")
                     if isinstance(raw.get("result"), dict) else None):
            if isinstance(node, dict) and node.get("finish_reason") in (
                    "length", "max_tokens", "error"):
                # إجابة مقطوعة ماتتبعتش كأنها كاملة.
                raise BrainError("incomplete native visual answer")
        if answer:
            logger.info("native vision answer read from %s", path)
            yield answer
            return
        inner = raw.get("result")
        deepest = (inner.get("result") if isinstance(inner, dict)
                   and isinstance(inner.get("result"), dict) else inner)
        keys = sorted(deepest) if isinstance(deepest, dict) else sorted(raw)
        raise BrainError(f"native visual answer missing (keys={keys})")


def build_client(entry, *, transport=None):
    route = _route_for(entry) or {"entry": entry, "model": _model_for(entry), "base_url": entry.base_url}
    return build_client_for_route(route, transport=transport)


def build_client_for_route(route: dict, *, transport=None):
    from app.brain.client import OpenAIChatClient

    entry = route["entry"]
    key = entry.key_value() if hasattr(entry, "key_value") else ""
    if route.get("protocol") == "workers-ai-image":
        return _CloudflareImageClient(route["url"], key, transport=transport)
    return OpenAIChatClient(
        base_url=route.get("base_url") or entry.base_url,
        api_key=key, model=route.get("model") or _model_for(entry),
        transport=transport, max_tokens=MAX_VISUAL_OUTPUT,
    )


async def _native_arabic_answer(route, question: str, images, session) -> str:
    """المسار الأصلي: سؤال بالإنجليزي، وصف إنجليزي قصير، إجابة عربية.

    قياس حي ١٨ ديسمبر ٢٠٢٦: Moondream بيرد صح وبسرعة على سؤال إنجليزي،
    وبيكرّر السؤال العربي كأنه إجابة. فالعربي بيتم في طبقة النص، والوصف
    الإنجليزي هو المصدر الوحيد للإجابة — مفيش تفصيل من عندنا.
    """
    from app import vision_language

    english = await vision_language.english_question(question, session=session)
    if not english:
        raise RuntimeError("تعذّر تجهيز سؤال إنجليزي للصورة")
    client = build_client_for_route(route)
    observation = ""
    stream = client.stream(messages_for(english, images)).__aiter__()
    try:
        while True:
            try:
                piece = await stream.__anext__()
            except StopAsyncIteration:
                break
            if piece:
                observation += piece
    finally:
        close = getattr(stream, "aclose", None)
        if close:
            await close()
    if not observation.strip():
        raise RuntimeError("مفيش وصف رجع من موديل الرؤية")
    arabic = await vision_language.arabic_answer(question, observation, session=session)
    if not arabic.strip():
        raise RuntimeError("تعذّرت صياغة الإجابة بالعربي")
    return arabic


async def stream_answer(question: str, images: Sequence[tuple[str, bytes]], *,
                        reserve=None, session=None):
    """يجرّب مسارات الرؤية بالترتيب ويسلّم اللي بيشتغل.

    بيطلع أحداث بالشكل ده:
      ("route", entry, model) — المزوّد اللي جاب الإجابة
      ("delta", piece) — قطعة نص
      ("failed", errors) — ولا مسار رجّع حاجة، والأسباب زي ما رجعت من المزوّد

    المسار الأصلي (Moondream) بيمشي بثلاث خطوات: سؤال بالإنجليزي، وصف،
    إجابة عربية. مسارات الشات بتاخد السؤال العربي زي ما هو.
    """
    check = reserve or memory_reserve
    routes = vision_routes()
    if not routes:
        yield ("failed", ["مفيش مزوّد رؤية متاح"])
        return
    errors: list[str] = []
    for route in routes:
        entry = route["entry"]
        model = route["model"]
        produced = False
        try:
            if route.get("protocol") == "workers-ai-image" and len(images) != 1:
                errors.append(f"{entry.key}: المسار الأصلي بياخد صورة واحدة")
                continue
            if not await check(entry):
                errors.append(f"{entry.key}: free vision quota unavailable")
                continue
            if route.get("protocol") == "workers-ai-image":
                answer = await asyncio.wait_for(
                    _native_arabic_answer(route, question, images, session),
                    timeout=NATIVE_TOTAL_SECONDS)
                yield ("route", entry, model)
                yield ("delta", answer)
                return
            client = build_client_for_route(route)
            stream = client.stream(messages_for(question, images)).__aiter__()
            loop = asyncio.get_running_loop()
            deadline = loop.time() + PER_PROVIDER_SECONDS
            try:
                while True:
                    time_left = deadline - loop.time()
                    if time_left <= 0:
                        raise asyncio.TimeoutError
                    try:
                        piece = await asyncio.wait_for(stream.__anext__(), timeout=time_left)
                    except StopAsyncIteration:
                        break
                    if not piece:
                        continue
                    if not produced:
                        produced = True
                        yield ("route", entry, model)
                    yield ("delta", piece)
            finally:
                close = getattr(stream, "aclose", None)
                if close:
                    await close()
        except Exception as exc:  # noqa: BLE001 — كل مسار بيفشل لوحده
            detail = "timeout" if isinstance(exc, asyncio.TimeoutError) else str(exc)[:240]
            errors.append(f"{getattr(entry, 'key', '?')}/{model}: {detail}")
            if produced:
                yield ("failed", errors)
                return
            continue
        if produced:
            return
        errors.append(f"{getattr(entry, 'key', '?')}/{model}: مفيش نص رجع")
    yield ("failed", errors)


async def read_text(question: str, images: Sequence[tuple[str, bytes]]):
    """نص الصور كامل مرة واحدة، مع أسباب فشل كل مسار لو مفيش نص."""
    pieces: list[str] = []
    errors: list[str] = []
    async for event in stream_answer(question, images):
        if event[0] == "delta":
            pieces.append(event[1])
        elif event[0] == "failed":
            errors = list(event[1])
    return ("" if errors else "".join(pieces)), errors


def note_for(images: Sequence[tuple[str, bytes]], entry) -> str:
    """سطر يقول للمستخدم الصورة اتبعتت فعلًا ولا لأ — بصراحة."""
    if not images:
        return ""
    if entry is None:
        return "الصورة مش هتتبعت للموديل — مفيش مزوّد بيشوف الصور متاح دلوقتي."
    return f"هحاول أقرا الصورة بالموديل ({_model_for(entry)})."
