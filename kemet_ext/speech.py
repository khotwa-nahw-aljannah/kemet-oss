"""الصوت: تحويل النص لكلام جاهز، وتجهيز اللي بيتقال بدل ما ندّعي إننا سمعناه.

الوحدة دي مش بتشتغل بمزوّد صوت مدفوع. اللي بتعمله:
- تقطيع الكلام لجمل قصيرة تتنطق واحدة ورا التانية، بوقفات محسوبة.
- ملف صوت مصري (سرعة ونبرة) بيتحط مرة واحدة.
- تجهيز طلب تحويل الكلام لنص (STT) بالشكل اللي المزوّد بيطلبه، مع
  الاعتراف إن التنفيذ محتاج مزوّد.
- قاعدة صريحة: مفيش ادعاء بملف صوتي لسه ماتعملش.
"""
from __future__ import annotations

from dataclasses import dataclass, field

SENTENCE_END = ("،", ".", "؟", "!", "…", ":", "\n")


@dataclass(frozen=True)
class VoiceProfile:
    name: str = "kemet-eg"
    lang: str = "ar-EG"
    rate: float = 1.0
    pitch: float = 1.0


DEFAULT_PROFILE = VoiceProfile()


@dataclass(frozen=True)
class Segment:
    text: str
    pause_ms: int = 120


@dataclass
class SpeechPlan:
    segments: list[Segment] = field(default_factory=list)
    profile: VoiceProfile = DEFAULT_PROFILE
    # d14-13: النص كان أطول من الحد، وآخر جزء ماقالوش. بيتقال للمستخدم صريح.
    truncated: bool = False

    @property
    def chars(self) -> int:
        return sum(len(s.text) for s in self.segments)

    @property
    def est_seconds(self) -> float:
        """تقدير زمن النطق: العربي في الكلام العادي حوالي ١٢ حرف في الثانية."""
        chars = self.chars or 0
        pauses = sum(s.pause_ms for s in self.segments) / 1000.0
        return round(chars / (12.0 * max(0.5, self.profile.rate)) + pauses, 1)


MAX_SPEECH_CHARS = 3000


def _is_number_separator(text: str, index: int) -> bool:
    """«3.14» و«10:30» مش نهاية جملة: الفاصل بين رقمين بيتساب."""
    if index == 0 or index + 1 >= len(text):
        return False
    return text[index - 1].isdigit() and text[index + 1].isdigit()


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    current = ""
    # d14-13: مفيش قص صامت هنا. التقسيم بيقرا النص كله، والقص (لو لزم)
    # بيحصل في `plan` اللي بتقول للمستخدم إن في جزء ماتقالش.
    body = text or ""
    for index, ch in enumerate(body):
        current += ch
        if ch in SENTENCE_END and not _is_number_separator(body, index):
            if current.strip():
                out.append(current.strip())
            current = ""
    if current.strip():
        out.append(current.strip())
    return out


def chunks(text: str, max_chars: int = 220) -> list[str]:
    """جمل قصيرة للتقطيع، ومفيش كلمة بتتقسم نصين."""
    out: list[str] = []
    for sentence in split_sentences(text):
        if len(sentence) <= max_chars:
            out.append(sentence)
            continue
        current = ""
        for word in sentence.split():
            candidate = f"{current} {word}".strip()
            if len(candidate) > max_chars and current:
                out.append(current)
                current = word
            else:
                current = candidate
        if current:
            out.append(current)
    return out


TRUNCATED_NOTE = "وفيه جزء من النص مش هيتقال — النص أطول من الحد."


def plan(text: str, profile: VoiceProfile = DEFAULT_PROFILE,
         max_chars: int = 220) -> SpeechPlan:
    segments = []
    pieces = chunks(text, max_chars)
    # حد أمان للنطق كله، بيتحسب على حروف كاملة (جمل كاملة) مش قص نص.
    kept: list[str] = []
    used = 0
    truncated = False
    for piece in pieces:
        if used + len(piece) > MAX_SPEECH_CHARS and kept:
            truncated = True
            break
        kept.append(piece)
        used += len(piece)
    if truncated:
        kept.append(TRUNCATED_NOTE)
    for index, piece in enumerate(kept):
        last = index == len(kept) - 1
        pause = 0 if last else (260 if piece.endswith(("؟", "!", ".")) else 140)
        segments.append(Segment(piece, pause))
    return SpeechPlan(segments, profile, truncated)


def stt_request(mime: str = "audio/ogg", language: str = "ar") -> dict:
    """شكل الطلب لتحويل كلام لنص. التنفيذ محتاج مزوّد — والكود بيقول كده."""
    return {
        "audio_mime": mime,
        "language": language,
        "needs_provider": True,
        "free_default": "مفيش بديل مجاني مضمون محلي: Web Speech API في كروم "
                        "ممكن يستخدم تعرّف سحابي، فمش بنعدّه محلي.",
    }


def never_claim_audio(produced: bool) -> str:
    """الكلام اللي بيتقال لو مفيش ملف صوت فعلي."""
    return "" if produced else "مقدرتش أطلع صوت دلوقتي — هقولك نص."
