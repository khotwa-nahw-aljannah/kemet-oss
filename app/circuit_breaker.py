"""قاطع الدائرة: بيتقفل على 429 بس، والـ500/timeout مش سبب قفل يوم كامل.

الفرق مهم: 429 معناها «بطّل تبعت دلوقتي» — وده اللي بيحرق الحصة لو كررنا.
أما 500 أو timeout أو DNS فدول أعطال عابرة، علاجها backoff وإعادة محاولة،
وممنوع يقفلوا المزوّد لباقي اليوم.

القواعد:
- ٣ ردود 429 متتالية على نفس (مزوّد، موديل) ⇒ مقفول لباقي اليوم.
- `Retry-After` لو المزوّد بعته ⇒ بنمشي عليه بدل أي تقدير من عندنا.
- أي رد مش 429 (نجاح أو عطل عابر) بيصفّر العدّاد.
"""

from __future__ import annotations

import datetime as _dt
import time

THRESHOLD = 3
DEFAULT_BACKOFF = 60.0     # لما 429 تيجي من غير Retry-After
# half-open: المزوّد المقفول بياخد probe بجدول متوسّع، بحد أقصى ٣ في اليوم.
PROBE_INTERVALS = (15 * 60.0, 60 * 60.0, 4 * 60 * 60.0)
MAX_PROBES_PER_DAY = 3
# القفل اليومي كان بيخلّي مزوّد اتلمّ عليه ٤٢٩ ثلاث مرات مقفول لآخر اليوم،
# وسلسلة المزوّدين تبقى من غيره (١٦ ديسمبر ٢٠٢٦: groq ماعليهوش ولا محاولة
# واحدة وده اللي خلّى كل سؤال بره البنك بلا رد). حدّ الـ٤٢٩ معدّل في الدقيقة
# مش عطل يوم: القفل بيخلّص بعد ١٠ دقايق والمزوّد بيرجع للسلسلة.
OPEN_WINDOW_SECONDS = 600.0

_state: dict[tuple[str, str], dict] = {}


def _today() -> str:
    return _dt.date.today().isoformat()


def _entry(provider: str, model: str) -> dict:
    key = (str(provider), str(model or ""))
    entry = _state.setdefault(
        key, {"day": _today(), "fails": 0, "open": False, "until": 0.0,
              "opened_at": 0.0, "probes": 0, "probe_stage": 0})
    if entry["day"] != _today():
        entry.update({"day": _today(), "fails": 0, "open": False, "until": 0.0,
                      "opened_at": 0.0, "probes": 0, "probe_stage": 0})
    return entry


def record(provider: str, model: str, status: int | None,
           retry_after: float | None = None,
           now: float | None = None) -> bool:
    """يسجل نتيجة محاولة. بيرجّع True لو القاطع اتقفل دلوقتي (٣ ردود 429)."""
    stamp = float(now if now is not None else time.time())
    entry = _entry(provider, model)
    if status == 429:
        entry["fails"] += 1
        if retry_after and retry_after > 0:
            entry["until"] = max(entry["until"], stamp + float(retry_after))
        else:
            entry["until"] = max(entry["until"], stamp + DEFAULT_BACKOFF)
        if entry["fails"] >= THRESHOLD and not entry["open"]:
            entry["open"] = True
            entry["opened_at"] = stamp
            entry["probe_stage"] = 0
            return True
        return False
    # أي حاجة تانية: عطل عابر أو نجاح ⇒ العدّاد يبدأ من أول وجديد.
    entry["fails"] = 0
    return False


REFUSAL_THRESHOLD = 2


def record_refusal(provider: str, model: str, now: float | None = None) -> bool:
    """المزوّد رفض الاسم/الطلب نفسه (مش زحمة): عطل، مش «مشغول».

    قبل كده الرفض ده (٤٠٠) كان بيصفّر العدّاد، فمزوّد بيرفض كل أسماء
    الاستدعاء فضل في السلسلة وبياخد نصيب من الطلبات، والطالب بيشوف رد
    فاضي. (١٧ ديسمبر ٢٠٢٦.)
    """
    stamp = float(now if now is not None else time.time())
    entry = _entry(provider, model)
    entry["fails"] += 1
    if entry["fails"] >= REFUSAL_THRESHOLD and not entry["open"]:
        entry["open"] = True
        entry["opened_at"] = stamp
        entry["probe_stage"] = 0
        return True
    return False


def is_open(provider: str, model: str, now: float | None = None) -> bool:
    """مقفول؟ (قفل اليوم، أو لسه في مدة Retry-After)."""
    entry = _state.get((str(provider), str(model or "")))
    if not entry or entry["day"] != _today():
        return False
    stamp = float(now if now is not None else time.time())
    if entry["open"]:
        return stamp < float(entry["opened_at"]) + OPEN_WINDOW_SECONDS
    return entry["until"] > stamp


def should_probe(provider: str, model: str, now: float | None = None) -> bool:
    """وقت probe؟ (مقفول، عدّى ميعاد المرحلة، ولسه تحت سقف ٣ في اليوم)."""
    entry = _state.get((str(provider), str(model or "")))
    if not entry or entry["day"] != _today() or not entry["open"]:
        return False
    if not is_open(provider, model, now):
        # نافذة القفل خلصت: مش محتاجين probe، المحاولة العادية بترجع.
        return False
    if entry["probes"] >= MAX_PROBES_PER_DAY:
        return False
    stage = min(entry["probe_stage"], len(PROBE_INTERVALS) - 1)
    stamp = float(now if now is not None else time.time())
    return stamp >= entry["opened_at"] + PROBE_INTERVALS[stage]


def record_probe(provider: str, model: str, ok: bool,
                 now: float | None = None) -> None:
    """نتيجة الـprobe: نجاح = يفتح ويصفّر العدّاد، فشل = المرحلة اللي بعدها."""
    stamp = float(now if now is not None else time.time())
    entry = _entry(provider, model)
    entry["probes"] += 1
    if ok:
        entry.update({"open": False, "fails": 0, "until": 0.0,
                      "opened_at": 0.0, "probe_stage": 0})
        return
    entry["probe_stage"] = min(entry["probe_stage"] + 1, len(PROBE_INTERVALS) - 1)
    entry["opened_at"] = stamp


def backoff_left(provider: str, model: str, now: float | None = None) -> float:
    entry = _state.get((str(provider), str(model or "")))
    if not entry or entry["day"] != _today():
        return 0.0
    stamp = float(now if now is not None else time.time())
    return max(0.0, entry["until"] - stamp)


def snapshot() -> dict[str, dict]:
    return {f"{provider}:{model}": dict(entry) for (provider, model), entry in _state.items()}


def reset() -> None:
    _state.clear()
