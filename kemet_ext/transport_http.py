"""نقل HTTP للمزوّدين: من غير أي مفتاح جوّه الكود، ومن غير أي شبكة في الاختبار.

المفتاح والعنوان بييجوا من البيئة وقت التشغيل. لو مش موجودين، النقل مش
متعريف وبنقول كده — مش بنحاول نلمس نت. وأي فشل بيتحوّل لنوع معروف
(rate_limit/timeout/unavailable/bad_request) عشان الـrouter يقرر.
"""
from __future__ import annotations

import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

from .providers import ProviderError

DEFAULT_TIMEOUT = 20
MAX_MODEL_BYTES = 1 * 1024 * 1024
MAX_RETRIES = 2
MAX_BACKOFF = 4.0
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def _host(url: str) -> str:
    return (urllib.parse.urlsplit(url).hostname or "").lower()


def check_endpoint(url: str) -> str:
    """المفتاح مبيتبعتش على http، ولا على عنوان مش http(s)."""
    parts = urllib.parse.urlsplit(url or "")
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ProviderError("bad_request", "عنوان المزوّد لازم يبقى https")
    if parts.scheme == "http" and _host(url) not in LOCAL_HOSTS:
        raise ProviderError("bad_request", "المفتاح مش بيتبعت على http لغير المحلي")
    return _host(url)


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """إعادة التوجيه مقبولة بس على نفس النطاق — المفتاح مايتبعش لنطاق تاني."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        if _host(newurl) != _host(req.full_url):
            raise ProviderError("bad_request", "إعادة توجيه لنطاق تاني — مرفوضة")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _default_opener():
    return urllib.request.build_opener(_SameHostRedirect()).open


def _retry_after(headers) -> float:
    raw = ""
    if headers is not None:
        try:
            raw = headers.get("retry-after") or ""
        except AttributeError:
            raw = ""
    try:
        return max(0.0, min(float(raw), MAX_BACKOFF))
    except (TypeError, ValueError):
        return 0.0


def from_env(env: dict[str, str], *, opener: Callable | None = None) -> Callable | None:
    """نقل جاهز لو الإعدادات موجودة، وإلا `None` بصراحة."""
    url = (env.get("KEMET_MODEL_URL") or "").strip()
    token = (env.get("KEMET_MODEL_TOKEN") or "").strip()
    if not url or not token:
        return None
    model = (env.get("KEMET_MODEL_NAME") or "").strip()
    return make(url=url, token=token, model=model, opener=opener)


def _answer(payload) -> str:
    if isinstance(payload, str):
        return payload
    if not isinstance(payload, dict):
        return ""
    for key in ("response", "text", "output", "answer"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value
    result = payload.get("result")
    if isinstance(result, dict):
        return _answer(result)
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            message = first.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                return message["content"]
            if isinstance(first.get("text"), str):
                return first["text"]
    return ""


MAX_JSON_BYTES = 2 * 1024 * 1024


def fetch_json(*, opener: Callable | None = None, timeout: int = 10) -> Callable:
    """`transport(url) -> JSON` للبحث: GET بسيط، بمهلة وحد للحجم."""
    open_url = opener or urllib.request.urlopen

    def transport(url: str):
        request = urllib.request.Request(url, headers={"accept": "application/json",
                                                       "user-agent": "kemet/1"})
        try:
            with open_url(request, timeout=timeout) as response:
                raw = response.read(MAX_JSON_BYTES + 1)
        except urllib.error.HTTPError as exc:
            raise ProviderError("unavailable", str(exc.code)) from exc
        except TimeoutError as exc:
            raise ProviderError("timeout", "بطيء") from exc
        except (urllib.error.URLError, OSError, http.client.HTTPException) as exc:
            raise ProviderError("unavailable", type(exc).__name__) from exc
        if len(raw) > MAX_JSON_BYTES:
            raise ProviderError("bad_request", "الرد أكبر من المسموح")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError("unavailable", "رد مش JSON") from exc

    return transport


def make(*, url: str = "", token: str = "", model: str = "",
         opener: Callable | None = None, timeout: int = DEFAULT_TIMEOUT,
         providers: dict | None = None, retries: int = MAX_RETRIES,
         sleep: Callable[[float], None] = time.sleep) -> Callable:
    """`transport(provider, prompt) -> str` حقيقي، بعنوان ومفتاح من برّه.

    `providers` بيخلي كل مزوّد ليه عنوانه ومفتاحه وموديله؛ من غيره الكل بياخد
    نفس الإعداد — وده كان بيخلّي السلسلة الاحتياطية وهمية.
    """
    open_url = opener or _default_opener()
    routes = dict(providers or {})

    def transport(provider, prompt: str) -> str:
        info = routes.get(getattr(provider, "name", ""), {})
        use_url = info.get("url", url)
        use_token = info.get("token", token)
        use_model = info.get("model", model)
        if not use_url or not use_token:
            raise ProviderError("unavailable", "مفيش إعداد للمزوّد ده")
        check_endpoint(use_url)          # قبل أي إرسال للمفتاح
        body: dict[str, object] = {"prompt": prompt}
        if use_model:
            body["model"] = use_model
        request = urllib.request.Request(
            use_url,
            data=json.dumps(body).encode("utf-8"),
            headers={"content-type": "application/json",
                     "authorization": f"Bearer {use_token}"},
            method="POST",
        )
        raw = b""
        for attempt in range(retries + 1):
            try:
                with open_url(request, timeout=timeout) as response:
                    raw = response.read(MAX_MODEL_BYTES + 1)
                break
            except urllib.error.HTTPError as exc:
                code = int(exc.code)
                if code == 429:
                    if attempt < retries:
                        pause = _retry_after(exc.headers) or min(2.0 ** attempt, MAX_BACKOFF)
                        sleep(pause)
                        continue
                    raise ProviderError("rate_limit", "429") from exc
                if code in (503, 502, 504):
                    if attempt < retries:
                        pause = _retry_after(exc.headers) or min(2.0 ** attempt, MAX_BACKOFF)
                        sleep(pause)
                        continue
                    raise ProviderError("unavailable", str(code)) from exc
                if code in (400, 422):
                    raise ProviderError("bad_request", str(code)) from exc
                if code in (401, 403):
                    raise ProviderError("auth", str(code)) from exc
                raise ProviderError("unavailable", str(code)) from exc
            except TimeoutError as exc:
                raise ProviderError("timeout", "بطيء") from exc
            except urllib.error.URLError as exc:
                # نص الخطأ ممكن يشيل العنوان؛ بنسجّل النوع بس.
                raise ProviderError(
                    "unavailable",
                    type(exc.reason).__name__ if isinstance(exc.reason, BaseException)
                    else "URLError") from exc
            except (OSError, http.client.HTTPException) as exc:
                # انقطاع في نص القراءة مش URLError — برضه بيتحوّل لنوع معروف.
                raise ProviderError("unavailable", type(exc).__name__) from exc
        if len(raw) > MAX_MODEL_BYTES:
            raise ProviderError("bad_request", "الرد أكبر من المسموح")
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError("unavailable", "رد مش JSON") from exc
        text = _answer(payload)
        if not text.strip():
            raise ProviderError("unavailable", "رد فاضي")
        return text

    return transport
