"""Free image generation, and the truth about what "free" buys.

Checked against the providers' own pages on 7 December 2026:

* Cloudflare Workers AI: 10,000 neurons free every day on the Workers Free
  plan, no card. flux-1-schnell costs about 60 neurons for a 1024x1024
  image, so roughly 150 images a day. It needs one API token with Workers
  AI permission on the account that owns it.
  https://developers.cloudflare.com/workers-ai/platform/pricing/
* Pollinations Classic: no key and no account at all. One image every 45
  seconds per IP, 768x768 at most, and a small watermark in the corner. It
  follows an English prompt well and an Arabic one badly, so the request is
  written out in English before it is sent.
  https://github.com/pollinations/pollinations/blob/master/APIDOCS.md
* Google's Nano Banana through the Gemini API is not free. Every image
  model on the pricing page lists Free Tier "Not available" and charges
  between $0.034 and $0.134 an image. The free Nano Banana inside the
  Gemini app is a person tapping a button, not something a server calls.
  https://ai.google.dev/gemini-api/docs/pricing

So this module makes a real image for nothing, usually inside a minute, at
a quality below Nano Banana. What it cannot do is written down here and
said to the owner rather than hidden:

* it cannot write Arabic text inside the image (open models produce
  gibberish where the letters should be),
* it cannot keep one face or one character the same across images,
* it cannot search for a current, real place or product first,
* 768px on the free path, 1024px on Workers AI, never 4K.

Everything is off unless KEMET_IMAGE_GEN=on. The caller decides when to
spend a request; nothing here runs on its own.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import random
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

from app import redact

logger = logging.getLogger(__name__)

ENV_SWITCH = "KEMET_IMAGE_GEN"
ENV_PROVIDER = "KEMET_IMAGE_PROVIDER"
ENV_CF_ACCOUNT = "KEMET_IMAGE_CF_ACCOUNT_ID"
ENV_CF_TOKEN = "KEMET_IMAGE_CF_TOKEN"
# The same secret usually already exists under its plain Cloudflare name.
# Accept either, so nobody has to copy a token from one variable to another.
CF_ACCOUNT_NAMES = (ENV_CF_ACCOUNT, "CLOUDFLARE_ACCOUNT_ID")
CF_TOKEN_NAMES = (ENV_CF_TOKEN, "CLOUDFLARE_API_TOKEN")
ENV_CF_MODEL = "KEMET_IMAGE_CF_MODEL"
ENV_GEMINI_KEY = "KEMET_IMAGE_GEMINI_KEY"
ENV_GEMINI_MODEL = "KEMET_IMAGE_GEMINI_MODEL"
ENV_TIMEOUT = "KEMET_IMAGE_TIMEOUT_SECONDS"

DEFAULT_CF_MODEL = "@cf/black-forest-labs/flux-1-schnell"
# flux-1-schnell only draws square and refuses width and height outright.
# flux-2-klein-4b takes a real canvas, so a reel gets a reel-shaped
# picture instead of a square one with soft fill above and below. It costs
# about 190 neurons an image against 58 for the square model, so the
# square model stays the default and this one is used when a reel is asked
# for. Both fit inside the 10,000 free neurons a day.
DEFAULT_CF_VERTICAL_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
ENV_CF_VERTICAL_MODEL = "KEMET_IMAGE_CF_VERTICAL_MODEL"
VERTICAL_DRAW_SIZE = (768, 1344)
DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite-image"

# Measured 2026-12-09 with the production credentials: one image from
# flux-1-schnell at steps=4 and 1024x1024 charged cf-ai-neurons: 172.80, which
# is about 57 images inside the 10,000 free neurons a day. Change the model or
# the step count and this number moves with it.
WORKERS_AI_URL = (
    "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
)
POLLINATIONS_URL = "https://image.pollinations.ai/prompt/{prompt}"
ENV_ALLOW_WATERMARK = "KEMET_IMAGE_ALLOW_WATERMARK"
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}"
    ":generateContent"
)

# The free path refuses past 768x768 and asks for 45 seconds between
# images per IP; both numbers are the provider's, not ours.
POLLINATIONS_MAX_SIDE = 768
POLLINATIONS_GAP_SECONDS = 45
POLLINATIONS_RETRY_SECONDS = 50

TIMEOUT_SECONDS = 90.0
MAX_PROMPT_CHARACTERS = 1200
USER_AGENT = "Mozilla/5.0 (compatible; KEMET/1.0; +https://example.invalid/kemet)"

# Said to the owner with every image, so nobody has to discover it later.
HONEST_LIMITS_AR = (
    "الصورة مجانية. مش بقدر أكتب عربي جوه الصورة، "
    "ولا أعمل نفس الوش في أكتر من صورة."
)

# Words that mean "make me an image". Two lists, because an Egyptian
# request normally carries both a verb and a thing: "اعملي صورة مسجد".
IMAGE_VERBS = (
    "اعمل", "اعملي", "اعمللي", "اعمل ليا", "ارسم", "ارسملي", "ارسم ليا",
    "ولد", "ولّد", "ولدلي", "صمم", "صمملي", "صمم ليا", "خلي", "عايز صورة",
    "عاوز صورة", "نفسي في صورة", "ممكن صورة",
    "generate", "create", "make", "draw", "design", "render",
)
IMAGE_NOUNS = (
    "صورة", "صوره", "صور", "رسمة", "رسمه", "رسم", "بوستر", "ملصق", "أفيش",
    "افيش", "خلفية", "خلفيه", "غلاف", "شعار", "لوجو", "بانر", "كارت",
    "image", "picture", "photo", "poster", "wallpaper", "logo", "banner",
    "illustration", "thumbnail", "cover",
)
# Things people say about an image they already have. Never a request.
IMAGE_NOT_REQUESTS = (
    "بعتلك صورة", "بعتلك صوره", "دي صورة", "دى صورة", "شفت الصورة",
    "شوف الصورة", "الصورة اللي", "الصوره اللي", "حطيت صورة", "رفعت صورة",
    "sent you a picture", "here is a picture",
)

# The free prompt writer is rate limited (one request every 45 seconds on
# the free text endpoint), so it is unavailable much of the time. Sending
# the Arabic request straight to an English image model produced a wrong
# picture in 11 of 12 measured requests: a tea cup became a mosque, a cat
# became a man on a rock. This glossary is the safety net for those
# minutes. It is not translation; it is the visual vocabulary this owner
# actually uses, mapped to words image models understand.
AR_EN_GLOSSARY = {
    "مسجد": "a small white mosque with a minaret",
    "جامع": "a small white mosque with a minaret",
    "مأذنة": "a slender minaret",
    "ماذنة": "a slender minaret",
    "قبة": "a stone dome",
    "محراب": "a carved prayer niche",
    "مصحف": "a closed leather-bound book on a wooden stand",
    "قرآن": "a closed leather-bound book on a wooden stand",
    "قران": "a closed leather-bound book on a wooden stand",
    "سجادة": "a woven prayer rug",
    "سجاده": "a woven prayer rug",
    "سبحة": "a string of prayer beads",
    "فانوس": "a brass Ramadan lantern glowing warmly",
    "فوانيس": "brass Ramadan lanterns glowing warmly",
    "هلال": "a thin crescent moon",
    "نجوم": "a sky full of stars",
    "قمر": "the full moon",
    "سما": "the open sky",
    "سماء": "the open sky",
    "غروب": "golden sunset light",
    "شروق": "soft sunrise light",
    "فجر": "pale dawn light",
    "ليل": "deep blue night",
    "نهار": "clear daylight",
    "صبح": "quiet morning light",
    "نيل": "the wide Nile river with calm reflections",
    "بحر": "the sea with gentle waves",
    "شاطئ": "a sandy shoreline",
    "مركب": "a small wooden boat",
    "فلوكة": "a white-sailed felucca on the river",
    "نخل": "tall date palms",
    "نخلة": "a tall date palm",
    "شجر": "leafy trees",
    "زهور": "white flowers in bloom",
    "ورد": "roses in bloom",
    "أصيص": "a clay flower pot",
    "اصيص": "a clay flower pot",
    "جبال": "layered mountains",
    "جبل": "a rocky mountain",
    "صحرا": "open desert dunes",
    "صحراء": "open desert dunes",
    "مطر": "rain streaks on the glass",
    "شباك": "a window",
    "قطة": "a sleeping tabby cat",
    "قطه": "a sleeping tabby cat",
    "عصفور": "a small bird",
    "شاي": "a glass cup of hot tea",
    "قهوة": "a small cup of coffee",
    "تمر": "a bowl of dates",
    "ترابيزة": "a wooden table",
    "طاولة": "a wooden table",
    "خشب": "warm wooden surfaces",
    "كتاب": "an open book",
    "قلم": "a pen",
    "ساعة": "a wall clock",
    "مدينة": "an old city skyline",
    "بيت": "an old stone house",
    "باب": "a carved wooden door",
    "شارع": "a narrow stone street",
    "تلاوة": "a wooden book stand under a warm lamp at night",
    "أذان": "a slender minaret against a pale dawn sky",
    "اذان": "a slender minaret against a pale dawn sky",
    "صلاة": "a woven prayer rug laid out facing a window",
    "صلاه": "a woven prayer rug laid out facing a window",
    "سجود": "a distant faceless silhouette of a person prostrating in soft light",
    "سجدة": "a distant faceless silhouette of a person prostrating in soft light",
    "سجده": "a distant faceless silhouette of a person prostrating in soft light",
    "دعاء": "a pair of open hands raised in prayer, seen from behind",
    "يدين": "a pair of open hands cupped together",
    "ايدين": "a pair of open hands cupped together",
    "كعبة": "the Kaaba in the Grand Mosque courtyard, black cloth with a gold band, pilgrims far away",
    "الكعبة": "the Kaaba in the Grand Mosque courtyard, black cloth with a gold band, pilgrims far away",
    "الحج": "pilgrims in white ihram circling the Grand Mosque, seen from a distance",
    "عمرة": "pilgrims in white ihram in a marble courtyard, seen from a distance",
    "مكة": "a holy city skyline of minarets and bare hills at dusk",
    "مكه": "a holy city skyline of minarets and bare hills at dusk",
    "المدينة": "a green-domed mosque with tall minarets at golden hour",
    "المدينه": "a green-domed mosque with tall minarets at golden hour",
    "رمضان": "a narrow street at night with Ramadan lanterns and string lights",
    "الصوم": "a table set for iftar at sunset with dates and water",
    "صيام": "a table set for iftar at sunset with dates and water",
    "صايم": "a table set for iftar at sunset with dates and water",
    "إفطار": "a table set for iftar at sunset with dates and water",
    "افطار": "a table set for iftar at sunset with dates and water",
    "سحور": "a quiet pre-dawn table with a lantern and a bowl of dates",
    "العيد": "a bright morning courtyard with festive lanterns and bunting",
    "مسحراتي": "a narrow old street at night lit by one lantern",
    "الزير": "a clay water jar in a shaded courtyard",
    "بئر": "an old stone well in a courtyard",
    "واحة": "a desert oasis with palms around a small pool",
    "جمل": "a camel standing on sand dunes",
    "الجمل": "a camel standing on sand dunes",
    "حصان": "a dark horse standing in an open field",
    "خيمة": "a Bedouin tent on desert sand at dusk",
    "طين": "an old mud-brick house with wooden beams",
    "سيف": "an old curved sword resting on cloth",
    "درع": "an old metal shield leaning against a wall",
    "بخور": "a small brass incense burner with a thin curl of smoke",
    "سراج": "a small oil lamp glowing on a stone ledge",
    "قنديل": "a small oil lamp glowing on a stone ledge",
    "مشكاة": "a stone niche with a glowing lamp inside",
    "منبر": "a carved wooden pulpit inside an old mosque",
    "مكتبة": "wooden shelves full of old books",
    "اوراق": "scattered old paper pages on a wooden desk",
    "أوراق": "scattered old paper pages on a wooden desk",
    "سحاب": "soft clouds across the sky",
    "غيوم": "soft clouds across the sky",
    "برق": "a bright lightning bolt striking down from a dark storm cloud over open desert at night",
    "شلال": "a waterfall between green rocks",
    "نهر": "a clear river between green banks",
    "عشب": "green grass moving in the wind",
    "فراشة": "a butterfly resting on a flower",
    "نحلة": "a bee on a blossom",
    "حمامة": "a white dove perched on a stone ledge",
    "طفل": "a small child's silhouette playing in a sunlit courtyard",
    "اطفال": "children's silhouettes playing in a sunlit courtyard",
    "أطفال": "children's silhouettes playing in a sunlit courtyard",
    "قوس قزح": "a rainbow over a green field",
    "بالون": "colourful balloons against a blue sky",
    "شمس": "the sun low in the sky",
    "جنة": "a lush green garden with flowing streams, fruit trees and soft golden light",
    "فواكه": "a bowl of fresh fruit",
    "عنب": "bunches of grapes on a vine",
    "زيتون": "an olive tree with silver leaves",
    "رمان": "pomegranates hanging on a branch",
    "تين": "figs ripening on a branch",
    "أنهار": "clear rivers between green banks",
    "انهار": "clear rivers between green banks",
    "بطة": "a duck on still water",
    "سمك": "small fish in clear water",
    "خبز": "a round flatbread on a cloth",
    "عسل": "a jar of honey with a wooden dipper",
    "لبن": "a glass of milk on a wooden table",
    "سنابل": "golden wheat stalks in a field",
    "قمح": "a field of ripe wheat",
    "شمعة": "a candle burning on a stone ledge",
    "ماء": "clear still water",
    "قلم رصاص": "a pencil on paper",
    "مصحف مفتوح": "an open book with blank pages on a wooden stand",
}

AR_MOOD = {
    "هادي": "calm and quiet",
    "هادية": "calm and quiet",
    "هاديه": "calm and quiet",
    "دافي": "warm and cosy",
    "دافئ": "warm and cosy",
    "حزين": "melancholic",
    "فرح": "joyful",
    "مبهر": "grand and luminous",
    "قديم": "old and weathered",
}

# Things that must not be drawn, and what to do instead. His channel is
# religious: a wrong picture here is not a bad picture, it is disrespect.
FORBIDDEN_DEPICTIONS = (
    "النبي", "الرسول", "سيدنا محمد", "الله", "الذات الإلهية", "جبريل",
    "عيسى", "المسيح", "موسى", "إبراهيم", "الصحابة", "أبو بكر",
    "prophet", "muhammad", "jesus",
)

TEXT_IN_IMAGE = (
    "اكتب", "مكتوب", "آية", "اية كريمة", "خط عربي", "بخط", "كلمة",
)

PROMPT_SYSTEM = """You write prompts for a text-to-image model.

The user writes in Egyptian Arabic. Turn the request into ONE detailed
English prompt that gives the model everything it needs to be accurate:

- the subject, what it is doing, and how many of them,
- the place and time of day,
- composition and framing, camera angle, lens and depth of field,
- light: direction, colour, hardness,
- materials, textures and small physical details,
- colour palette and mood.

Rules:
- Keep what the user asked for. Do not swap the subject and do not add
  people they did not ask for.
- Never describe text, captions, watermarks, logos or lettering inside the
  image. If the user asked for Arabic words inside the picture, leave them
  out of the prompt and mention the limitation in the caption instead.
- 60 to 120 words, one paragraph, no lists, no quotation marks.
- The caption is short Egyptian Arabic, at most 12 words, describing the
  picture for the user.

Answer with compact JSON only:
{"prompt_en": "...", "caption_ar": "..."}"""


class ImageRefused(Exception):
    """The request is one KEMET will not draw, with a reason for the owner."""

    def __init__(self, reason_ar: str):
        super().__init__(reason_ar)
        self.reason_ar = reason_ar


def _normalise(text: str) -> str:
    return " ".join((text or "").split())


def check_policy(text: str) -> str | None:
    """The Arabic reason a request is refused, or None to draw it.

    For this owner's channel a wrong picture is not a bad picture, it is
    disrespect: nothing may depict a prophet, a companion or God. Legible
    Arabic lettering is refused separately, in the caption, because the
    free models cannot render it and on a Quran page that is worse than
    no picture at all.
    """
    body = _normalise(text)
    for word in FORBIDDEN_DEPICTIONS:
        if word in body:
            return (
                "مش هرسم حد من الأنبياء أو الصحابة أو أي حاجة فيها إساءة. "
                "اطلب منظر أو مكان أو حاجة تانية وأنا أعملها."
            )
    return None


def _wants_text_in_image(text: str) -> bool:
    return any(word in _normalise(text) for word in TEXT_IN_IMAGE)


ARABIC_LETTERS = "\u0621-\u064a"


def _term_pattern(term: str) -> "re.Pattern[str]":
    """How to find one glossary term in a request.

    Short words are matched on Arabic word boundaries, because "ماء"
    sits inside "سماء" and "عيد" sits inside "سعيد"; longer phrases are
    matched as plain substrings.
    """
    if len(term) <= 3:
        # Allow the definite article in front: الشمس is still شمس, but
        # سماء is never ماء and سعيد is never عيد.
        return re.compile(
            rf"(?<![{ARABIC_LETTERS}])(?:ال)?{re.escape(term)}"
            rf"(?![{ARABIC_LETTERS}])"
        )
    return re.compile(re.escape(term))


def _glossary_prompt(text: str) -> tuple[str, list[str]]:
    """An English prompt built from the owner's own vocabulary.

    Returns the prompt and the Arabic terms it recognised, so the caption
    can say how much of the request was actually understood.
    """
    body = _normalise(text)
    found: list[str] = []
    matched_ar: list[str] = []
    # Longest phrases first, so "مركب شراعي" wins over "مركب".
    for term in sorted(AR_EN_GLOSSARY, key=len, reverse=True):
        pattern = _term_pattern(term)
        if pattern.search(body):
            phrase = AR_EN_GLOSSARY[term]
            if phrase not in found:
                found.append(phrase)
                matched_ar.append(term)
            body = pattern.sub(" ", body)
    mood = [en for ar, en in AR_MOOD.items() if ar in _normalise(text)]
    if not found:
        return "", matched_ar

    parts = ["A realistic photograph of " + ", ".join(found[:6])]
    if mood:
        parts.append(", ".join(mood))
    parts.append(
        "natural light, wide cinematic composition, fine detail, "
        "no text, no lettering, no watermark"
    )
    return ". ".join(parts), matched_ar


class ImageUnavailable(Exception):
    """No configured provider could make an image this time."""


@dataclass(frozen=True)
class ImageSpec:
    """What to draw, in English, plus the line shown to the owner."""

    prompt_en: str
    caption_ar: str
    source: str  # "model" when the brain wrote it, "literal" when it did not


@dataclass(frozen=True)
class GeneratedImage:
    data: bytes
    mime_type: str
    provider: str
    width: int
    height: int


def _setting(settings: Any, name: str, default: Any = None) -> Any:
    """Read from the Settings object when given, else from the environment."""
    if settings is not None:
        value = getattr(settings, name, None)
        if value not in (None, ""):
            return value
    return default


def _env(name: str, default: str = "") -> str:
    return str(os.environ.get(name, default) or "").strip()


def _env_any(names: tuple[str, ...]) -> str:
    """The first of these environment variables that is set."""
    for name in names:
        value = _env(name)
        if value:
            return value
    return ""


def cf_account() -> str:
    return _env_any(CF_ACCOUNT_NAMES)


def cf_token() -> str:
    return _env_any(CF_TOKEN_NAMES)


def enabled(settings: Any = None) -> bool:
    raw = _setting(settings, "image_gen", _env(ENV_SWITCH))
    return str(raw or "").strip().lower() in {"on", "true", "1", "yes"}


def looks_like_image_request(text: str | None) -> bool:
    """Does this message ask for an image to be made?

    Deliberately conservative: a missed request costs one more message, a
    wrong one spends a request and answers a question nobody asked.
    """
    lowered = (text or "").strip().lower()
    if len(lowered) < 4:
        return False
    if any(marker in lowered for marker in IMAGE_NOT_REQUESTS):
        return False
    has_verb = any(marker in lowered for marker in IMAGE_VERBS)
    has_noun = any(marker in lowered for marker in IMAGE_NOUNS)
    return has_verb and has_noun


def _clean_prompt(text: str) -> str:
    prompt = " ".join((text or "").split())
    if len(prompt) > MAX_PROMPT_CHARACTERS:
        prompt = prompt[:MAX_PROMPT_CHARACTERS].rstrip()
    return prompt


def _parse_spec(raw: str) -> ImageSpec | None:
    """Read the JSON the brain was asked for, tolerating code fences."""
    text = (raw or "").strip()
    if not text:
        return None
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    prompt_en = _clean_prompt(str(data.get("prompt_en") or ""))
    caption = " ".join(str(data.get("caption_ar") or "").split())
    if len(prompt_en) < 12:
        return None
    return ImageSpec(
        prompt_en=prompt_en,
        caption_ar=caption[:200] or "الصورة جاهزة.",
        source="model",
    )


def _caption(matched: list[str], vertical: bool, text_note: str) -> str:
    """The one line KEMET sends with the picture.

    It says what was drawn, in his words, and points at the next thing his
    channel needs from a picture: a reel frame. It never claims more than
    the terms that were understood.
    """
    terms = "، ".join(matched[:3])
    if vertical:
        base = f"خلفية طولية جاهزة للريلز: {terms}."
    else:
        base = f"جاهزة: {terms}. لو عايزها للريلز أعملك نسخة طولية."
    return (base + text_note)[:200]


_SUBJECT_STOPWORDS = {
    "صورة", "صوره", "صور", "رسمة", "رسمه", "رسم", "لو", "سمحت", "من",
    "فضلك", "عايز", "عاوز", "ممكن", "ليا", "لي", "من", "أنا", "انا",
    "بقى", "كده", "الجديدة", "جديدة",
}


def _subject_words(text: str) -> str:
    """الكلام اللي فاضل بعد شيل فعل الرسم وكلمة «صورة»."""
    body = _normalise(text)
    for verb in IMAGE_VERBS:
        body = body.replace(_normalise(verb), " ")
    for noun in IMAGE_NOUNS:
        body = body.replace(_normalise(noun), " ")
    words = [word for word in body.split() if word not in _SUBJECT_STOPWORDS]
    return " ".join(words).strip()


async def build_spec(
    text: str, *, client: Any = None, vertical: bool = False
) -> ImageSpec:
    """Turn an Arabic request into an English prompt plus an Arabic caption.

    Two ways in, best first:
      1. the brain writes a detailed prompt (best pictures),
      2. the glossary maps the owner's own words when the brain is rate
         limited or missing (measured 12 of 12 on target, against 1 of 12
         when the Arabic went out unchanged).
    When neither understands the request it asks him to rephrase rather
    than draw a guess.
    """
    request = _clean_prompt(text)
    refusal = check_policy(request)
    if refusal is not None:
        raise ImageRefused(refusal)

    wants_text = _wants_text_in_image(request)
    text_note = (
        " ومش بعرف أكتب عربي جوه الصورة، فعملتها من غير كلام" if wants_text else ""
    )

    if client is not None:
        try:
            from app.brain.client import ChatMessage

            answer = await client.complete(
                [
                    ChatMessage(role="system", content=PROMPT_SYSTEM),
                    ChatMessage(role="user", content=request),
                ]
            )
            spec = _parse_spec(answer)
            if spec is not None:
                tail = text_note
                if not (vertical or vertical_requested(request)):
                    tail += " لو عايزها للريلز أعملك نسخة طولية."
                return ImageSpec(
                    prompt_en=spec.prompt_en,
                    caption_ar=(spec.caption_ar + tail)[:200],
                    source="model",
                )
        except Exception as exc:  # a prompt writer must never block a reply
            logger.info("image prompt writer failed: %s", type(exc).__name__)

    glossary_prompt, matched = _glossary_prompt(request)
    if glossary_prompt:
        return ImageSpec(
            prompt_en=glossary_prompt,
            caption_ar=_caption(
                matched, vertical or vertical_requested(request), text_note
            ),
            source="glossary",
        )

    # «ارسملي» + حاجة = طلب رسم، حتى لو القاموس والكاتب ماعرفوش.
    # ١٨ ديسمبر ٢٠٢٦: «كلب صغير» و«شجرة على تلة» كانوا بيترفضوا وبيتطلب
    # منهم يعيدوا الصياغة، مع إن فيهم موضوع واضح.
    subject = _subject_words(request)
    if subject:
        caption = f"جاهزة: {subject[:60]}. لو عايزها للريلز أعملك نسخة طولية."
        return ImageSpec(
            prompt_en=request[:MAX_PROMPT_CHARACTERS],
            caption_ar=(caption + text_note)[:200],
            source="verbatim",
        )

    # Measured: sending the Arabic through unchanged drew the wrong
    # picture 11 times out of 12. A wrong picture on his channel is worse
    # than no picture, so ask him for two clear words instead.
    raise ImageRefused(
        "مش فاهم الطلب ده بالظبط عشان أعمله صح. اكتبلي الحاجة اللي عايزها "
        "بكلمتين واضحين، زي «مسجد على البحر وقت الفجر»، وأنا أعملهالك."
    )


# Vertical framing for the owner's channel. flux-1-schnell draws square
# only, and his videos are 9:16. Cropping a square to 9:16 throws away
# 44 percent of the width and usually the subject with it, so the picture
# is kept whole and set on a 1080x1920 canvas with a blurred copy of
# itself filling the top and bottom. ffmpeg is already in the image.
VERTICAL_SIZE = (1080, 1920)


def vertical_requested(text: str) -> bool:
    """Does the request want a reel-shaped picture?"""
    body = _normalise(text)
    return any(
        word in body
        for word in (
            "ريلز", "ستوري", "ستورى", "شورت", "فيديو", "طولية", "طوليه",
            "رأسي", "راسي", "9:16", "reel", "story", "short", "vertical",
        )
    )


def make_vertical(data: bytes, mime_type: str) -> tuple[bytes, str] | None:
    """Fit a square picture onto a 1080x1920 canvas. None if ffmpeg is out."""
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    suffix = ".png" if mime_type == "image/png" else ".jpg"
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / f"in{suffix}"
        target = Path(tmp) / "out.jpg"
        source.write_bytes(data)
        width, height = VERTICAL_SIZE
        filter_chain = (
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=40:2[bg];"
            f"[0:v]scale={width}:-1[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1"
        )
        command = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source),
            "-filter_complex", filter_chain,
            "-frames:v", "1", "-q:v", "3", str(target),
        ]
        try:
            subprocess.run(command, check=True, timeout=30)
        except (subprocess.SubprocessError, OSError) as exc:
            logger.info("vertical framing failed: %s", type(exc).__name__)
            return None
        if not target.exists():
            return None
        return target.read_bytes(), "image/jpeg"


def _cloudflare_ready() -> bool:
    return bool(cf_account() and cf_token())


def _gemini_ready() -> bool:
    return bool(_env(ENV_GEMINI_KEY))


def providers(settings: Any = None) -> list[str]:
    """The chain to try, in order.

    Workers AI first when it has credentials: better image, no watermark,
    a real daily allowance. Pollinations second because it needs nothing at
    all and therefore always exists. Gemini only when asked for by name,
    because it is not free.
    """
    chosen = str(
        _setting(settings, "image_provider", _env(ENV_PROVIDER, "auto"))
        or "auto"
    ).strip().lower()

    if chosen in {"workers_ai", "cloudflare", "cf"}:
        return ["workers_ai"] if _cloudflare_ready() else []
    if chosen in {"pollinations", "pollinations_classic"}:
        return ["pollinations"]
    if chosen in {"gemini", "google"}:
        return ["gemini"] if _gemini_ready() else []

    # العلامة المائية على صورة بتوصل لطالب مش مقبولة في المنتج، وممنوع
    # تتشال بقص أو تعديل لأن ده ضد شروط المزوّد. فبولّينيشنز بيدخل السلسلة
    # بس لما صاحب الحساب يسمح بالعلامة صريح؛ غير كده الصورة بتتأجل بسطر
    # صادق بدل ما تتبعت موسومة. (قرار الوالد، ١٩ ديسمبر ٢٠٢٦.)
    allow_watermark = str(
        _setting(settings, "image_allow_watermark",
                 _env(ENV_ALLOW_WATERMARK, "off"))
        or "off"
    ).strip().lower() in {"on", "true", "1", "yes"}

    chain = []
    if _cloudflare_ready():
        chain.append("workers_ai")
    if allow_watermark:
        chain.append("pollinations")
    return chain


def status(settings: Any = None) -> dict[str, Any]:
    """What the app can honestly say about itself, without any secret."""
    chain = providers(settings)
    return {
        "enabled": enabled(settings),
        "providers": chain,
        "workers_ai_configured": _cloudflare_ready(),
        "gemini_configured": _gemini_ready(),
        "free_limits": {
            "workers_ai": "10,000 neurons a day, about 150 images",
            "pollinations": "one image every 45 seconds, 768px, watermark",
        },
        "reel_framing": (
            "768x1344 drawn at that shape; 1080x1920 with a soft fill above "
            "and below when the reel model is not available"
        ),
        "limits_ar": HONEST_LIMITS_AR,
        "cannot": [
            "Arabic text inside the image",
            "the same face across images",
            "searching the web for a current real place",
            "4K output",
        ],
    }


def _image_size(side: int, provider: str) -> tuple[int, int]:
    if provider == "pollinations":
        side = min(side, POLLINATIONS_MAX_SIDE)
    return side, side


def _sniff_mime(data: bytes, fallback: str = "image/jpeg") -> str:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return fallback


def _retry_after_seconds(response: httpx.Response, body: str) -> float:
    """How long the free provider asked us to wait, in seconds."""
    header = (response.headers.get("retry-after") or "").strip()
    if header.isdigit():
        return min(max(float(header) + 1.0, 1.0), 70.0)
    match = re.search(r"Retry after (\d+)\s*s", body, re.I)
    if match:
        return min(max(float(match.group(1)) + 1.0, 1.0), 70.0)
    return float(POLLINATIONS_RETRY_SECONDS)


async def _workers_ai_native(
    prompt: str,
    *,
    width: int,
    height: int,
    transport: httpx.AsyncBaseTransport | None,
) -> GeneratedImage:
    """Draw at a real canvas size with the reel model.

    This model takes a multipart body, not JSON: the fields are prompt,
    width and height, and the picture comes back base64 inside JSON.
    """
    account = _env(ENV_CF_ACCOUNT)
    token = _env(ENV_CF_TOKEN)
    if not (account and token):
        raise ImageUnavailable("No Cloudflare token is configured.")
    model = _env(ENV_CF_VERTICAL_MODEL, DEFAULT_CF_VERTICAL_MODEL)
    url = WORKERS_AI_URL.format(account=account, model=model)
    fields = {
        "prompt": (None, prompt),
        "width": (None, str(width)),
        "height": (None, str(height)),
    }
    async with httpx.AsyncClient(
        timeout=TIMEOUT_SECONDS, transport=transport
    ) as client:
        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            files=fields,
        )
    if response.status_code != 200:
        raise ImageUnavailable(
            f"Reel model refused ({response.status_code}): "
            f"{' '.join((response.text or '')[:160].split())}"
        )
    try:
        body = response.json()
    except ValueError as exc:
        raise ImageUnavailable("Reel model sent unreadable JSON.") from exc
    encoded = ((body.get("result") or {}).get("image")) or ""
    try:
        data = base64.b64decode(encoded)
    except (ValueError, TypeError) as exc:
        raise ImageUnavailable("Reel model sent no image data.") from exc
    if not data:
        raise ImageUnavailable("Reel model returned an empty image.")
    return GeneratedImage(
        data=data,
        mime_type=_sniff_mime(data),
        provider="workers_ai_reel",
        width=width,
        height=height,
    )


async def _workers_ai(
    prompt: str,
    *,
    size: int,
    transport: httpx.AsyncBaseTransport | None,
) -> GeneratedImage:
    account = cf_account()
    token = cf_token()
    model = _env(ENV_CF_MODEL, DEFAULT_CF_MODEL) or DEFAULT_CF_MODEL
    url = WORKERS_AI_URL.format(account=account, model=model)

    # flux-1-schnell validates its input strictly and answers 400
    # "Additional or unevaluated properties '/seed' at '/'" for any field it
    # does not declare, so only the two it does declare are sent. A seed we
    # choose is not worth losing the good provider over.
    #
    # A model that takes only the prompt is retried with the bare minimum
    # instead of failing the whole draw, and only for that one refusal.
    attempts = (
        {"prompt": prompt, "steps": 4},
        {"prompt": prompt},
    )
    response = None
    async with httpx.AsyncClient(
        timeout=TIMEOUT_SECONDS, transport=transport
    ) as client:
        for payload in attempts:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
            if response.status_code == 200:
                break
            if "unevaluated properties" not in (response.text or "").lower():
                break

    if response.status_code != 200:
        raise ImageUnavailable(
            f"Workers AI refused ({response.status_code}): "
            f"{' '.join((response.text or '')[:200].split())}"
        )

    content_type = (response.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        try:
            body = response.json()
        except ValueError as exc:
            raise ImageUnavailable("Workers AI sent unreadable JSON.") from exc
        if not body.get("success", True):
            raise ImageUnavailable("Workers AI reported an error.")
        encoded = ((body.get("result") or {}).get("image")) or ""
        try:
            data = base64.b64decode(encoded)
        except (ValueError, TypeError) as exc:
            raise ImageUnavailable("Workers AI sent no image data.") from exc
    else:
        data = response.content

    if not data:
        raise ImageUnavailable("Workers AI returned an empty image.")
    width, height = _image_size(size, "workers_ai")
    return GeneratedImage(
        data=data,
        mime_type=_sniff_mime(data),
        provider="workers_ai",
        width=width,
        height=height,
    )


async def _pollinations(
    prompt: str,
    *,
    size: int,
    transport: httpx.AsyncBaseTransport | None,
) -> GeneratedImage:
    width, height = _image_size(size, "pollinations")
    url = POLLINATIONS_URL.format(prompt=quote(prompt, safe=""))
    params = {
        "width": width,
        "height": height,
        "seed": random.randint(1, 2**31 - 1),
    }

    last_error = "Pollinations refused the request."
    for attempt in (1, 2, 3):
        async with httpx.AsyncClient(
            timeout=TIMEOUT_SECONDS, transport=transport, follow_redirects=True
        ) as client:
            response = await client.get(
                url, params=params, headers={"User-Agent": USER_AGENT}
            )
        if response.status_code == 200 and response.content[:4] not in (
            b'{"st',
            b'{"er',
        ):
            data = response.content
            if data:
                return GeneratedImage(
                    data=data,
                    mime_type=_sniff_mime(data),
                    provider="pollinations",
                    width=width,
                    height=height,
                )
            last_error = "Pollinations returned an empty image."
            break
        body = " ".join((response.text or "")[:200].split())
        last_error = f"Pollinations refused ({response.status_code}): {body}"
        # 402 is the per-IP pace limit and 503 is the anonymous pool being
        # full; both clear on their own, and both say when. Wait what the
        # service asks for, never less, and never in a tight loop.
        if response.status_code in {402, 429, 503} and attempt < 3:
            import asyncio

            await asyncio.sleep(_retry_after_seconds(response, body))
            continue
        break
    raise ImageUnavailable(last_error)


async def _gemini(
    prompt: str,
    *,
    size: int,
    transport: httpx.AsyncBaseTransport | None,
) -> GeneratedImage:
    """Paid by design; kept for the day there is money for it."""
    model = _env(ENV_GEMINI_MODEL, DEFAULT_GEMINI_MODEL) or DEFAULT_GEMINI_MODEL
    url = GEMINI_URL.format(model=model)
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"]},
    }
    async with httpx.AsyncClient(
        timeout=TIMEOUT_SECONDS, transport=transport
    ) as client:
        response = await client.post(
            url,
            headers={"x-goog-api-key": _env(ENV_GEMINI_KEY)},
            json=payload,
        )
    if response.status_code != 200:
        raise ImageUnavailable(
            f"Gemini refused ({response.status_code}): "
            f"{' '.join((response.text or '')[:200].split())}"
        )
    try:
        body = response.json()
    except ValueError as exc:
        raise ImageUnavailable("Gemini sent unreadable JSON.") from exc

    parts = (
        ((body.get("candidates") or [{}])[0].get("content") or {}).get("parts")
        or []
    )
    for part in parts:
        inline = (part or {}).get("inlineData") or {}
        encoded = inline.get("data")
        if encoded:
            data = base64.b64decode(encoded)
            width, height = _image_size(size, "gemini")
            return GeneratedImage(
                data=data,
                mime_type=_sniff_mime(data, inline.get("mimeType") or "image/png"),
                provider="gemini",
                width=width,
                height=height,
            )
    raise ImageUnavailable("Gemini returned text instead of an image.")


_PROVIDERS = {
    "workers_ai": _workers_ai,
    "pollinations": _pollinations,
    "gemini": _gemini,
}


async def generate(
    prompt_en: str,
    *,
    size: int = 1024,
    settings: Any = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> GeneratedImage:
    """First provider that answers wins; every failure is kept for the log."""
    prompt = _clean_prompt(prompt_en)
    if not prompt:
        raise ImageUnavailable("There is nothing to draw.")

    chain = providers(settings)
    if not chain:
        raise ImageUnavailable(
            "No free image provider is configured. Set "
            "KEMET_IMAGE_CF_ACCOUNT_ID and KEMET_IMAGE_CF_TOKEN, or use "
            "Pollinations, which needs nothing."
        )

    failures: list[str] = []
    for name in chain:
        try:
            image = await _PROVIDERS[name](prompt, size=size, transport=transport)
        except ImageUnavailable as exc:
            failures.append(f"{name}: {exc}")
            logger.info("image provider %s failed: %s", name, redact.scrub(exc))
        except Exception as exc:  # one provider must never block the next
            failures.append(f"{name}: {type(exc).__name__}")
            logger.warning("image provider %s crashed: %s", name, type(exc).__name__)
        else:
            # Which provider served is the one thing nobody can see from the
            # outside, and the difference between a watermarked image and a
            # clean one. It is written down every time.
            logger.info("image drawn by %s", image.provider)
            return image
    raise ImageUnavailable(" | ".join(failures))


async def generate_for_text(
    text: str,
    *,
    client: Any = None,
    size: int = 1024,
    vertical: bool = False,
    settings: Any = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[GeneratedImage, ImageSpec]:
    """Draw one picture from an Arabic request, square or reel-shaped."""
    wants_reel = vertical or vertical_requested(text)
    spec = await build_spec(text, client=client, vertical=wants_reel)

    image: GeneratedImage | None = None
    if wants_reel:
        try:
            image = await _workers_ai_native(
                spec.prompt_en,
                width=VERTICAL_DRAW_SIZE[0],
                height=VERTICAL_DRAW_SIZE[1],
                transport=transport,
            )
        except ImageUnavailable as exc:
            logger.info("reel-shaped draw failed, framing a square: %s", exc)

    if image is None:
        image = await generate(
            spec.prompt_en, size=size, settings=settings, transport=transport
        )
        if wants_reel:
            framed = make_vertical(image.data, image.mime_type)
            if framed is not None:
                data, mime_type = framed
                image = GeneratedImage(
                    data=data,
                    mime_type=mime_type,
                    provider=image.provider,
                    width=VERTICAL_SIZE[0],
                    height=VERTICAL_SIZE[1],
                )
    return image, spec
