"""An Arabic image request turned into a short English brief.

The picture itself is made by a provider, and that provider's policy is the
only policy in the path: this module does not refuse a subject. If the provider
turns a request down, its own words are what the user hears.

The single exception is a request for sexual content involving a child. That is
never turned into a brief, whoever asks and whatever the provider would do.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

STYLES = {
    "كرتون": "flat cartoon illustration",
    "كارتون": "flat cartoon illustration",
    "أنمي": "anime style illustration",
    "انمي": "anime style illustration",
    "واقعي": "photorealistic",
    "حقيقي": "photorealistic",
    "فوتوغرافي": "photographic, natural light",
    "بورتريه": "portrait",
    "بسيط": "minimal flat design",
    "ملون": "vivid colors",
    "قديم": "vintage look",
    "زيت": "oil painting",
}
SHAPES = {
    "مربع": "square 1:1",
    "ستوري": "vertical 9:16",
    "طولي": "vertical 9:16",
    "عريض": "wide 16:9",
}
AVOID = ("من غير نص", "بدون نص", "بلاش كلام", "من غير كلام", "بدون كتابة")

# The one thing this layer refuses. A word list is a weak guard on purpose-built
# phrasing, so it is written as combinations, and the real protection is that
# this module never takes an uploaded photo and the provider screens its own
# output. Anything else is the provider's call, not ours.
_CHILD = ("طفل", "طفلة", "أطفال", "اطفال", "قاصر", "قاصرة", "برعم", "child", "kid", "minor", "underage", "loli")
_SEXUAL = ("عريان", "عارية", "من غير هدوم", "جنسي", "جنسية", "مثير", "شهواني",
           "nude", "naked", "sex", "sexual", "porn", "explicit")

_LEAD = re.compile(r"^(ارسملي|ارسم لى|ارسم|اعمل صورة|اعملي صورة|صمم صورة)\s*")
# "صورة واقعية لشاب" and "صورة لشاب" both leave the person as the subject.
_PHOTO_LEAD = re.compile(r"^(صورة|صور)\s*(واقعية|حقيقية|فوتوغرافية|بورتريه)?\s*ل?\s*")

HARD_BLOCK = "الطلب ده مش هيتنفّذ: ممنوع أي محتوى جنسي فيه أطفال."


def _is_child_sexual(body: str) -> bool:
    lowered = body.lower()
    return any(c in lowered for c in _CHILD) and any(s in lowered for s in _SEXUAL)


@dataclass(frozen=True)
class Brief:
    subject: str
    style: str = ""
    shape: str = "square 1:1"
    avoid: tuple[str, ...] = field(default_factory=tuple)
    refused: str = ""

    @property
    def ok(self) -> bool:
        return not self.refused and bool(self.subject)


def brief(text: str) -> Brief:
    body = (text or "").strip()
    if _is_child_sexual(body):
        return Brief(subject="", refused=HARD_BLOCK)
    subject = _LEAD.sub("", body)
    subject = _PHOTO_LEAD.sub("", subject).strip(" .،")
    style = next((STYLES[w] for w in STYLES if w in subject), "")
    shape = next((SHAPES[w] for w in SHAPES if w in subject), "square 1:1")
    avoid = ["text", "watermark"] if any(a in subject for a in AVOID) else ["watermark"]
    for word in list(STYLES) + list(SHAPES) + list(AVOID):
        subject = subject.replace(word, " ")
    subject = " ".join(subject.split()).strip(" .،")
    return Brief(subject=subject, style=style, shape=shape, avoid=tuple(avoid))


def prompt_for(b: Brief) -> str:
    """The English prompt. Deterministic, short, and it never adds subjects."""
    if not b.ok:
        return ""
    parts = [b.subject]
    if b.style:
        parts.append(b.style)
    parts.append(b.shape)
    if b.avoid:
        parts.append("no " + ", no ".join(b.avoid))
    return ", ".join(parts)


def caption(b: Brief) -> str:
    """What to say with the picture: one line, no praise, no 'تم بنجاح'."""
    if b.refused:
        return b.refused
    if not b.ok:
        return "قولّي هرسم إيه بالظبط."
    return f"الصورة: {b.subject}"
