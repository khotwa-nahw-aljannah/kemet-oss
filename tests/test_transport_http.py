"""اختبارات النقل: أنواع الفشل، والشكل اللي بيرجع منه الرد."""
from __future__ import annotations

import io
import json
import urllib.error

import pytest

from kemet_ext import transport_http
from kemet_ext.providers import ProviderError


def _make(**kwargs):
    """نقل للاختبار: من غير نوم حقيقي بين المحاولات."""
    kwargs.setdefault("sleep", lambda _seconds: None)
    return transport_http.make(**kwargs)


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def _opener(payload=None, *, code=None, raises=None):
    seen = {}

    def opener(request, timeout=None):
        seen["url"] = request.full_url
        seen["body"] = json.loads(request.data.decode("utf-8"))
        seen["headers"] = dict(request.headers)
        seen["timeout"] = timeout
        if raises is not None:
            raise raises
        if code is not None:
            raise urllib.error.HTTPError(request.full_url, code, "خطأ", {}, None)
        return _Response(json.dumps(payload).encode("utf-8"))

    opener.seen = seen
    return opener


def test_no_env_means_no_transport():
    assert transport_http.from_env({}) is None
    assert transport_http.from_env({"KEMET_MODEL_URL": "https://x"}) is None


def test_env_builds_a_transport():
    t = transport_http.from_env({"KEMET_MODEL_URL": "https://x", "KEMET_MODEL_TOKEN": "t"},
                               opener=_opener({"response": "تمام"}))
    assert t is not None and t(None, "سؤال") == "تمام"


def test_prompt_and_model_go_in_the_body():
    opener = _opener({"response": "تمام"})
    t = transport_http.make(url="https://x", token="secret", model="m1", opener=opener)
    t(None, "سؤال")
    assert opener.seen["body"] == {"prompt": "سؤال", "model": "m1"}
    assert "Bearer secret" in opener.seen["headers"].get("Authorization", "")


def test_openai_shaped_answer_is_read():
    opener = _opener({"choices": [{"message": {"content": "من الشكل التاني"}}]})
    assert transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س") == "من الشكل التاني"


def test_429_is_a_rate_limit():
    opener = _opener(code=429)
    with pytest.raises(ProviderError) as err:
        transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "rate_limit"


def test_400_is_a_bad_request_and_is_not_retried():
    opener = _opener(code=400)
    with pytest.raises(ProviderError) as err:
        transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "bad_request"


def test_401_is_an_auth_problem():
    opener = _opener(code=401)
    with pytest.raises(ProviderError) as err:
        transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "auth"


def test_timeout_is_a_timeout():
    opener = _opener(raises=TimeoutError())
    with pytest.raises(ProviderError) as err:
        transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "timeout"


def test_network_error_is_unavailable():
    opener = _opener(raises=urllib.error.URLError("مقطوع"))
    with pytest.raises(ProviderError) as err:
        transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "unavailable"


def test_empty_answer_is_a_failure_not_a_reply():
    opener = _opener({"response": "   "})
    with pytest.raises(ProviderError) as err:
        transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "unavailable"


def test_non_json_body_is_a_failure():
    def opener(_request, timeout=None):
        return _Response(b"<html>not json</html>")

    with pytest.raises(ProviderError) as err:
        transport_http.make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "unavailable"


# px2-25 — المفتاح مبيتبعتش على http ولا لنطاق تاني
def test_a_plain_http_endpoint_is_refused_before_the_token_is_sent():
    sent = []

    def opener(request, timeout=None):
        sent.append(request.full_url)
        return _Response(b"{}")

    with pytest.raises(ProviderError, match="http"):
        _make(url="http://provider.example/v1", token="t", opener=opener)(None, "س")
    assert sent == []


def test_a_cross_host_redirect_is_refused():
    handler = transport_http._SameHostRedirect()

    class _Req:
        full_url = "https://api.one.example/v1"

    with pytest.raises(ProviderError, match="نطاق"):
        handler.redirect_request(_Req(), None, 302, "moved", {},
                                 "https://evil.example/steal")


def test_a_redirect_on_the_same_host_is_allowed():
    handler = transport_http._SameHostRedirect()

    class _Req:
        full_url = "https://api.one.example/v1"

    import urllib.request

    request = urllib.request.Request("https://api.one.example/v1", data=b"{}")
    with pytest.raises(urllib.error.HTTPError):
        # نفس النطاق: مسموح — الأب بيحاول يكمل، فبيرمي HTTPError من غير جسم
        handler.redirect_request(request, None, 307, "moved", {},
                                 "https://api.one.example/v2")


# px2-30 — إعادة المحاولة مع احترام Retry-After
def test_a_429_is_retried_then_gives_up_with_the_right_kind():
    sleeps = []

    def opener(request, timeout=None):
        raise urllib.error.HTTPError(request.full_url, 429, "بطيء", {"retry-after": "1"}, None)

    with pytest.raises(ProviderError) as err:
        _make(url="https://x", token="t", opener=opener,
              sleep=sleeps.append)(None, "س")
    assert err.value.kind == "rate_limit"
    assert sleeps == [1.0, 1.0]          # اتنين إعادة محاولة، وبعدها توقف


def test_a_429_then_a_good_answer_works():
    state = {"n": 0}

    def opener(request, timeout=None):
        state["n"] += 1
        if state["n"] == 1:
            raise urllib.error.HTTPError(request.full_url, 429, "بطيء", {}, None)
        return _Response(json.dumps({"text": "أهلاً"}).encode("utf-8"))

    assert _make(url="https://x", token="t", opener=opener,
                 sleep=lambda _s: None)(None, "س") == "أهلاً"
    assert state["n"] == 2


def test_a_400_is_never_retried():
    calls = []

    def opener(request, timeout=None):
        calls.append(1)
        raise urllib.error.HTTPError(request.full_url, 400, "غلط", {}, None)

    with pytest.raises(ProviderError) as err:
        _make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert err.value.kind == "bad_request" and len(calls) == 1


# px2-31 — نص الخطأ مش بيتسرّب للسجل
def test_a_connection_error_does_not_carry_the_url_into_the_message():
    import urllib.error as ue

    def opener(request, timeout=None):
        raise ue.URLError("https://secret-host.example/?token=abc123")

    with pytest.raises(ProviderError) as err:
        _make(url="https://x", token="t", opener=opener, sleep=lambda _s: None)(None, "س")
    assert "secret-host" not in str(err.value) and "abc123" not in str(err.value)
