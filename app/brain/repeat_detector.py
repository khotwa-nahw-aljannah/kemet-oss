"""كاشف التكرار على مستويين: إعادة إرسال، وإعادة صياغة.

(أ) **إعادة إرسال**: نفس السؤال بنفس النص خلال ٣٠ ثانية = retry من الشبكة أو
ضغطة تانية. بيترد من الكاش ومابيتحسبش سؤال جديد (شوف `reply_cache`).

(ب) **إعادة صياغة**: المستخدم العالق بيعيد السؤال بكلمات تانية، مش بنفس النص.
فالفحص هنا تشابه Cosine على متجهات ثلاثيات الحروف (n-grams) — محلي وحتمي،
مفيش embedding خارجي ومفيش نداء شبكة. العتبة ٠٫٩٥، وبيتفعّل عند ٣ إصابات.

ولما يتفعّل **مابيرفضش**: بيرد من الكاش بسطر توضيحي — لأن ٣ أسئلة معناها إن
الرد الأول كان قاصر، مش إن الطالب غلطان.
"""

from __future__ import annotations

import hashlib
import math
import re

# تشابه ثلاثيات الحروف أقسى من تشابه الـembeddings: إعادة صياغة بكلمة واحدة
# بتطلع ~٠٫٩٤ (مثال: «المفعول به» → «المفعول بيه»). فالعتبة هنا ٠٫٩٠ مش ٠٫٩٥.
THRESHOLD = 0.90
HITS = 3
LOOKBACK = 5
RESEND_SECONDS = 30

LINE = (
    "السؤال ده جاي بنفس المعنى تالت مرة — ده نفس الرد اللي فوق، "
    "فمفيش حاجة جديدة هقولها. قوللي الجزء اللي لسه مش واضح بالتحديد "
    "(المطلوب، ولا الخطوة اللي وقفت عندها) وأنا أكمّل من هناك."
)

RESEND_NOTE = "(نفس الرسالة اتكررت خلال ٣٠ ثانية — ده نفس الرد، واتحسبت مرة واحدة.)"


TASHKEEL = re.compile("[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_ALEF = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه"})


def normalise_arabic(value) -> str:
    """تطبيع قبل أي مقارنة: تشكيل وتطويل بره، والألف/الياء/التاء متوحّدة، وترقيم بره."""
    body = str(value or "")
    body = TASHKEEL.sub("", body)
    body = body.translate(_ALEF)
    body = re.sub(r"[^\w\s]", " ", body)
    return " ".join(body.split()).strip().lower()


def _normalise(value) -> str:
    return normalise_arabic(value)


def fingerprint(question) -> str:
    return hashlib.sha256(_normalise(question).encode("utf-8")).hexdigest()


def _grams(text: str) -> dict[str, int]:
    body = _normalise(text).replace(" ", "")
    if len(body) < 3:
        return {body: 1} if body else {}
    counts: dict[str, int] = {}
    for i in range(len(body) - 2):
        gram = body[i:i + 3]
        counts[gram] = counts.get(gram, 0) + 1
    return counts


def similarity(left, right) -> float:
    """تشابه Cosine بين متجهات ثلاثيات الحروف."""
    a, b = _grams(str(left or "")), _grams(str(right or ""))
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    shared = set(a) & set(b)
    if not shared:
        return 0.0
    dot = sum(a[g] * b[g] for g in shared)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


def _text_of(item) -> str:
    if isinstance(item, dict):
        return str(item.get("text") or item.get("content") or item.get("message") or "")
    return str(item or "")


def jaccard(left, right) -> float:
    """تشابه الكلمات: بيمسك إعادة ترتيب الجملة اللي الـtrigram بيضيعها."""
    a = set(_normalise(left).split())
    b = set(_normalise(right).split())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


JACCARD_THRESHOLD = 0.80
# أقل من كده الـtrigram مش مستقر: نصوص قصيرة بتتشابه بالغلط.
SHORT_TOKENS = 6


def _too_short(question) -> bool:
    from app.brain import tokenizer

    return tokenizer.estimate(question) < SHORT_TOKENS


def _questions(history) -> list[str]:
    asked = []
    for item in reversed(list(history or [])):
        if isinstance(item, dict) and item.get("role") not in (None, "user"):
            continue
        body = _text_of(item)
        if _normalise(body):
            asked.append(body)
        if len(asked) >= LOOKBACK:
            break
    return asked


def _matches(left, right, threshold: float = THRESHOLD) -> bool:
    if _normalise(left) == _normalise(right):
        return True
    # حارس الطول: النصوص القصيرة مطابقة تامة بس.
    if _too_short(right):
        return False
    return (similarity(left, right) >= threshold
            or jaccard(left, right) >= JACCARD_THRESHOLD)


def is_stuck(history, question, threshold: float = THRESHOLD,
             hits: int = HITS) -> bool:
    """٣ أسئلة سابقة قريبة من السؤال الحالي (trigram أو Jaccard)؟"""
    if not _normalise(question):
        return False
    matches = [q for q in _questions(history) if _matches(q, question, threshold)]
    return len(matches) >= hits - 1
