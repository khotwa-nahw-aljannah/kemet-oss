"""Draft replies and keep the conversation memory in step.

Two rules hold everywhere in this module:

1. The brain never sends. It writes a draft into the outbox, and the draft
   still needs the owner's approval before the worker may deliver it.
2. A model failure never breaks message ingestion. Callers get a status
   dictionary, and inbound messages stay recorded either way.
"""

from __future__ import annotations

from pathlib import Path

import asyncio
import hashlib
import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any, Sequence
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import (
    banks,
    companion,
    image_gen,
    institutions,
    rate_limit,
    redact,
    skills,
    timing,
    timetable,
    tool_executor,
    tts,
    unified,
    web_search,
)
from app.brain import (
    assistant_memory,
    memory_importance,
    prompt_budget,
    claim_ledger,
    provenance,
    claims,
    followup,
    grounding,
    memory_rules,
    language_guard,
    number_words,
    off_context,
    reply_guard,
    reply_hygiene,
    stable_facts,
    sourcing,
)
from app.brain.client import (
    BrainError,
    BrainNotConfigured,
    ChatMessage,
    OpenAIChatClient,
)
from app.brain import history_budget
from app.brain import irab_guard
from app.brain import latex_scrub
from app.brain.prompts import (
    NO_REPLY_MARKER,
    build_extraction_messages,
    build_messages,
    parse_facts,
)
from app.media import MediaError, MediaStore, media_payload
from app import search_candidates
from app.memory_repository import MemoryRepository
from app.outbox_repository import OutboxConflict, OutboxError, OutboxRepository

logger = logging.getLogger(__name__)

MEMORY_TYPE_TURN = "conversation"
MEMORY_TYPE_FACT = "fact"

# Short acknowledgements ("تمام", "ok") are not worth a model call or a
# memory row; a real instruction or question is.
MIN_TEXT_FOR_MEMORY = 12
MIN_TEXT_FOR_EXTRACTION = 40

MAX_REPLY_CHARACTERS = 4096

# Media reaches the brain as a label, never as content: there is no vision
# in this service. A label must not be answered as if it were something the
# person said, so every label gets a reply decided here instead of the model.
# A flood is not a dead bot. Over the budget the answer is a line decided
# here, not silence: silence is what he could not tell from a broken bot.
RATE_LIMIT_NOTICE = (
    "رسايلك وصلت كتير في وقت قصير. استنى دقيقة وابعتلي تاني."
)

MEDIA_LABELS = (
    "[بعت صورة]",
    "[بعت فيديو]",
    "[بعت ملف]",
    "[بعت ملصق]",
    "[بعت ملف صوتي]",
    "[بعت رسالة صوتية]",
)

MEDIA_NOTICES = {
    "[بعت صورة]": (
        "وصلت الصورة، بس مش بشوف الصور لحد ما نشغل قراءة الصور. "
        "لو محتاج حاجة فيها، اكتبلي إيه المطلوب."
    ),
    "[بعت فيديو]": (
        "وصلت الفيديو، بس مش بشوف الفيديوهات لحد ما نشغل قراءة الصور. "
        "لو محتاج حاجة فيه، اكتبلي إيه المطلوب."
    ),
    "[بعت ملف]": (
        "وصلت الملف، بس مش بفتح الملفات دلوقتي. "
        "لو محتاج حاجة فيه، اكتبلي إيه المطلوب."
    ),
    "[بعت ملصق]": (
        "وصلت الملصق، بس مش بشوف الصور دلوقتي. لو محتاج حاجة، اكتبلي."
    ),
    "[بعت ملف صوتي]": (
        "وصلت الملف الصوتي، بس مش قادر أسمعه دلوقتي. اكتبلي اللي فيه."
    ),
    "[بعت رسالة صوتية]": (
        "وصلت الرسالة الصوتية، بس مش قادر أسمعها دلوقتي. اكتبلي اللي فيها."
    ),
}



# Markdown that the model still slips into Telegram despite the prompt. The
# strip happens here as well as in the prompt, because a rule in the prompt is
# a request and this is the guarantee: he never sees ** or a numbered list.
_BOLD = re.compile(r"\*\*|__")
_FENCE = re.compile(r"```[a-zA-Z]*")
_SOURCE_LINE = re.compile(r"(?:^|\n)\s*(?:المصدر|مصدر|Source)\s*:.*$", re.S)
_LIST_MARK = re.compile(r"^\s*(?:[-*•–]|\d+[.)])\s+")
_HEADING = re.compile(r"^\s*#{1,6}\s*")
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)

_GREETINGS = (
    "السلام عليكم ورحمة الله وبركاته",
    "السلام عليكم ورحمة الله",
    "السلام عليكم",
    "سلام عليكم",
    "ازيك",
    "إزيك",
    "ازايك",
    "صباح الخير",
    "مساء الخير",
    "هاي",
    "أهلا",
    "اهلا",
    "اخبارك",
    "أخبارك",
    "عامل ايه",
    "عامله ايه",
    "ايه الاخبار",
    "إيه الأخبار",
    "كيف حالك",
    "hello",
    "hi",
)

# كلمات زيادة على التحية مابتخليهاش سؤال: «اخبارك ايه النهاردة؟».
_GREETING_FILLER = {
    "ايه", "إيه", "النهاردة", "النهارده", "اليوم", "دلوقتي", "دلوقت",
    "يا", "باشا", "حبيبي", "كده", "انت", "انتي", "بقى",
}


def _looks_like_greeting(text: str) -> bool:
    """True only when the message is a greeting and nothing else.

    A greeting that carries a question is a question: «السلام عليكم،
    الاشتراك بكام؟» used to come back as the canned greeting and the question
    was dropped. So the greeting is peeled off first, and what is left has to
    carry no letter and no digit for this to count as a greeting.
    """
    body = (text or "").strip().lower()
    if not body or len(body) > 40:
        return False
    for greeting in _GREETINGS:
        if not body.startswith(greeting):
            continue
        rest = body[len(greeting):]
        if any(char.isalnum() for char in rest):
            words = {word for word in re.split(r"[^\w]+", rest) if word}
            if not words <= _GREETING_FILLER:
                continue
        return True
    return False


def _greeting_reply(text: str) -> str:
    body = (text or "").strip()
    if "السلام" in body:
        return "وعليكم السلام ورحمة الله. اتفضل، محتاج إيه؟"
    return "أهلاً بيك. اتفضل، محتاج إيه؟"


def _fallback_reply(text: str) -> str:
    """What to say when the model wanted to stay silent on a human message."""
    body = (text or "").strip()
    if _looks_like_greeting(body):
        return _greeting_reply(body)
    if len(body) <= 12:
        return "مفهمتش قصدك. اكتبهولي بشكل تاني؟"
    return "مفهمتش قصدك. اكتبهولي بشكل تاني؟"


# Questions a source cannot answer better than a person: what to do, and what
# a word means. Both lists are closed and short on purpose, and a question that
# is not on them keeps its search.
_ADVICE_SHAPES = (
    "اعمل ايه",
    "اذاكر ازاي",
    "اذاكرها ازاي",
    "ازاي اذاكر",
    "ازاي ابدا",
    "ابدا منين",
    "تنصحني",
    "نصيحتك",
    "نصيحه",
    "احسن طريقه",
    "ارتب وقتي",
    "انظم وقتي",
    "انظم مذاكرتي",
    "اركز اكتر",
    "ازاي اركز",
)

_DEFINITION_SHAPES = (
    "يعني ايه",
    "يعنى ايه",
    "ايه معني",
    "ايه معنى",
    "تعريف",
    "معناها ايه",
    "معناه ايه",
)

# A named thing is a thing a source can be wrong about.
_NAMED_THING = re.compile(
    r"شركه|شركة|موقع|تطبيق|برنامج|قناه|قناة|http|www\.|[A-Za-z]"
)


# Topics where a wrong answer costs him something he cannot check: his health,
# his religion, or his money and the law. A message on one of these keeps its
# search even when its shape is advice or a definition, so «إيه أحسن طريقة
# لعلاج الصداع؟» is not answered from memory. The markers are matched inside
# the folded words on purpose: the safe direction here is a marker found in a
# word that did not mean it, which only keeps a search that was optional.
_TOPIC_MARKERS = tuple(
    sourcing.match_normalise(marker)
    for marker in (
        # his health
        "مرض", "علاج", "دوا", "اعراض", "فيتامين", "وزن", "وجع", "صداع",
        "سكر", "ضغط", "انيميا", "ضهر", "صحه", "صحتي", "دكتور", "طبيب",
        "مستشفي", "اكتئاب", "قلق", "نفسي", "حمل", "حامل", "كحه", "زكام",
        "سخونيه", "حراره", "نوم", "توتر", "وسواس", "ارهاق", "تطعيم",
        "التهاب", "حساسيه", "سرطان", "تحليل", "فحص", "مغص", "دوخه",
        "اسهال", "فيروس", "عدوى", "مناعه", "مناع", "ضرس", "اسنان", "مرهق",
        "تعبان",
        # his religion
        "حكم", "حرام", "حلال", "فتوي", "زكاه", "صلاه", "حديث", "ربا", "سنه",
        "صيام", "صوم", "صايم", "طلاق", "قران", "ميراث", "ورث",
        "وضوء", "توضا", "العمره", "للعمره", "توبه", "تفسير", "الحج", "حج", "احج",
        # money and the law
        "عقد", "قانون", "ضريبه", "بنك", "فايده", "قرض", "شتري", "بيع",
        "ايجار", "تمليك", "تامين", "غرامه", "قضيه", "محكمه", "فلوس",
        "راتب", "مرتب", "ميزانيه", "مصروف", "محامي", "مخالفه", "سجن", "اسهم", "توكيل",
        "ادخار", "دخر",
    )
)


# «الحج» is the one marker that must not match inside a longer word: «الحجة» and
# «الحجج» are ordinary speech for a reason or an argument, and the letters of
# «الحج» sit at the front of both. The pilgrimage word counts only when nothing
# that could extend it comes next, so a plain substring match is wrong for it.
_TAIL_SENSITIVE_MARKERS = ("الحج",)
_TAIL_SENSITIVE_TAIL = re.compile(r"[هةج]")
# «حج» is a whole word or it is nothing: «حجة» و«حججز»... «حجز» و«الحجج» must stay
# out, while «حج التمتع» is the pilgrimage and counts.
_WHOLE_WORD_MARKERS = ("حج",)
# A verb the same way: «أحج» / «هاحج» / «ناحج», and «احجز» stays out because the
# letter after the word is a letter. The prefix set is the present-tense letters;
# «أ» folds to «ا», so «أحج» is already the marker itself.
# «توضا» is a verb marker for the same reason: «وضوء» is the noun, and «أتوضأ»
# does not contain it. One prefix letter covers «يتوضأ» و«تتوضأ» و«فليتوضأ».
_VERB_MARKERS = ("احج", "توضا")
_VERB_PREFIXES = "انتهي"
_ARABIC_LETTER = re.compile(r"[\u0621-\u064a]")
# A word can carry one of the one-letter particles and still be that word:
# «لحج الفريضة» is the pilgrimage, «والحج» too.
# The one-letter particles, and the present-tense letters too: «هحج» و«نحج» و«تحج»
# و«يحج» are the verb with the future or the person in front, and «هحج» is the one
# he writes. «محجوز» stays out because «م» is neither, and «احجز» because the
# letter after the word is a letter.
_CLITIC = "وفبلك" + "انتهي"


def _names_a_costly_topic(text: str | None) -> bool:
    """True when the message names something a wrong answer could cost him."""
    folded = sourcing.match_normalise(text)
    for marker in _TOPIC_MARKERS:
        if (
            marker in _TAIL_SENSITIVE_MARKERS
            or marker in _WHOLE_WORD_MARKERS
            or marker in _VERB_MARKERS
        ):
            continue
        if marker in folded:
            return True
        # The article after «ل» turns ال into لل: «للحج» carries «الحج».
        if marker.startswith("ال") and ("لل" + marker[2:]) in folded:
            return True
    for marker in _TAIL_SENSITIVE_MARKERS:
        if marker not in _TOPIC_MARKERS:
            continue
        forms = [marker]
        if marker.startswith("ال"):
            # the article after «ل» turns ال into لل: «للحج» carries «الحج»
            forms.append("لل" + marker[2:])
        for form in forms:
            start = folded.find(form)
            while start != -1:
                following = folded[start + len(form) : start + len(form) + 1]
                if not following or not _TAIL_SENSITIVE_TAIL.match(following):
                    return True
                start = folded.find(form, start + 1)
    for marker in _VERB_MARKERS:
        if marker not in _TOPIC_MARKERS:
            continue
        start = folded.find(marker)
        while start != -1:
            before = folded[start - 1 : start] if start else ""
            after = folded[start + len(marker) : start + len(marker) + 1]
            ok_before = not _ARABIC_LETTER.match(before or " ") or before in _VERB_PREFIXES
            if ok_before and not _ARABIC_LETTER.match(after or " "):
                return True
            start = folded.find(marker, start + 1)
    for marker in _WHOLE_WORD_MARKERS:
        if marker not in _TOPIC_MARKERS:
            continue
        start = folded.find(marker)
        while start != -1:
            before = folded[start - 1 : start] if start else ""
            after = folded[start + len(marker) : start + len(marker) + 1]
            clean_before = not _ARABIC_LETTER.match(before or " ")
            if not clean_before and before in _CLITIC and start >= 1:
                clean_before = not _ARABIC_LETTER.match(folded[start - 2 : start - 1] or " ")
            if clean_before and not _ARABIC_LETTER.match(after or " "):
                return True
            start = folded.find(marker, start + 1)
    return False


def _purely_advice_or_definition(text: str | None) -> bool:
    """True only for a question that is advice or a definition and nothing else.

    «أذاكر إزاي؟» and «يعني إيه الفلترة؟» are answered from general knowledge,
    and a search returns pages that cannot answer them. Everything else keeps
    the search, and the reply carries the general-knowledge label either way:

      - the shape has to be on the closed advice or definition list;
      - no digit and no figure written in words;
      - no price, date or count intent;
      - nothing named: no شركة/موقع/تطبيق/برنامج/قناة word, no Latin letters,
        no product the alias table knows and no official page for one;
      - not a question about the service itself;
      - no word from the health, religion or money-and-law list.

    One miss keeps the strict treatment, because a search skipped when it was
    needed turns into an answer about a real thing with nothing behind it.
    """
    body = (text or "").strip()
    if not body:
        return False
    folded = sourcing.normalise(body)
    if not any(shape in folded for shape in _ADVICE_SHAPES + _DEFINITION_SHAPES):
        return False
    if sourcing.has_digit(body) or number_words.figures(body):
        return False
    if sourcing.question_profile(body).intent is not None:
        return False
    if _NAMED_THING.search(body):
        return False
    if claim_ledger.products_asked(body) or web_search.official_pages(body):
        return False
    if _asks_about_the_service(body):
        return False
    if _names_a_costly_topic(body):
        return False
    return True


# A message that talks about him carries something to remember, so the
# extraction call stays. These are the openers and verbs that do that. The
# list errs wide on purpose: a fact we fail to keep is worse than a call we
# spend for nothing.
_SELF_REFERENCE = re.compile(
    r"(?:^|[\s،,.!؟?؛:\"'])[وف]?(?:"
    r"أنا|انا|عندي|عندى|معايا|معي|بحب|بكره|بذاكر|بدرس|بشتغل|بستخدم|بتعلم|"
    r"ساكن|نفسي|حابب|حابة|عايز|عاوز|عايزة|محتاج|محتاجة|اسمي|سني|عمري|أهلي|"
    r"صحابي|مدرستي|جامعتي|شغلي|خطتي|قررت|ناوي|هدخل|هسافر|هبدأ|"
    r"امبارح|النهارده|دلوقتي|دايما|كل يوم|بقالي|بقالى|خلصت|بدأت|اتعلمت|"
    r"بتاعي|بتاعتي|بتاعه|بتاعتها|عليّ|عليا|ليّ|ليا|منّي|"
    r"بحس|بشوف|بفهم|بتعب|بعرف|"
    r"مراتي|جوزي|بابا|ماما|أختي|أخويا|ابني|بنتي|ولادي|والدي|والدتي|والدها|والده|"
    r"امتحاني|امتحاناتي|درجاتي|مذاكرتي|مدرسيني"
    r")(?:$|[\s،,.!؟?؛:\"'])"
)

# The service itself: what it costs, what a plan includes, activation,
# settings, the app's own options, and the app's own voice and PDF handling.
# The list is closed and small on purpose.
_SERVICE_TOPIC = re.compile(
    r"(?:^|[\s،,.!؟?؛:\"'])[وف]?(?:"
    r"اشتراك|الاشتراك|باقة|الباقة|باقات|السعر|سعر|أسعار|اسعار|الثمن|بكام|"
    r"تفعيل|تفعّل|أفعل|افعل|إعدادات|اعدادات|خيار|خيارات|أوبشن|اوبشن|"
    r"التطبيق|تطبيق|كيميت|البوت|بوت|الموقع|الصوت|صوت|الرسايل|الرسائل|"
    r"الردود|ردود|pdf|بي دي إف|السبورة|التجويد|تذكير|الإشعارات|الاشعارات|"
    r"مهمة|ملخص|تيك توك|ticktick"
    r")(?:$|[\s،,.!؟?؛:\"'])",
    re.I,
)


def _asks_about_the_service(text: str) -> bool:
    """True only for a question about KEMET itself.

    The memory extraction is a second model call on every message of
    MIN_TEXT_FOR_EXTRACTION characters or more. It is skipped only when the
    message asks about the service and nothing else: what it costs, what a
    plan includes, activation, settings, the app's own options, its voice and
    its PDF handling. Every other message keeps the call, questions included,
    because a fact about him matters more than a call saved. The self
    reference check is the safety net: a message that talks about him keeps
    the call even when it also asks about the app.
    """
    body = (text or "").strip()
    if not body or _SELF_REFERENCE.search(body):
        return False
    if not _SERVICE_TOPIC.search(body):
        return False
    sentences = [s for s in re.split(r"(?<=[.!؟?؛\n])\s+", body) if s.strip()]
    if not sentences:
        return False
    return all(sentence.strip().endswith(("؟", "?")) for sentence in sentences)



def _cairo_today():
    """The owner's calendar day, so a dated answer names his date."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Africa/Cairo")).date()


def _digits(value: str) -> str:
    """A phone number reduced to its digits, so +20 101... matches 20101..."""
    return "".join(ch for ch in (value or "") if ch.isdigit())

CODE_REQUEST_HINTS = (
    "كود", "برنامج", "دالة", "سكريبت", "بايثون", "python", "javascript",
    "function", "script", "html", "css", "api", "خوارزمية", "algorithm",
)

MAX_STEP_LINES = 10


def _two_sided_answer(sides: list[str], accepted: list) -> str | None:
    """One line per side, or a refusal when the spans do not line up.

    Read-only: it quotes the sentences the gate accepted, one per side, and
    only when every side states the same period. Two figures over different
    spans are not a comparison, so they are refused rather than paired.
    """
    lines: list[str] = []
    periods: set[str | None] = set()
    for side in sides:
        wanted = claim_ledger.identity_of(side)
        # A page lends its authority only to the product it is a page for. A
        # sentence that merely names the other product outranks nothing: taken
        # first, Netflix's page would answer the Spotify side with Netflix's
        # own figure under a Spotify label.
        chosen = None
        for span in accepted:
            page = claim_ledger.identity_of(getattr(span, "page_product", "") or "")
            if page and wanted & page:
                chosen = span
                break
        if chosen is None:
            # No page declares this product. A sentence that names it can
            # still answer, but never one whose page declares another product.
            for span in accepted:
                page = claim_ledger.identity_of(getattr(span, "page_product", "") or "")
                if page and not (wanted & page):
                    continue
                have = claim_ledger.identity_of(getattr(span, "sentence", "") or "")
                if wanted & have:
                    chosen = span
                    break
        sentence = (getattr(chosen, "sentence", "") or "").strip() if chosen else ""
        if not sentence:
            return None
        periods.add(claim_ledger.period_of(sentence))
        # Each side ends its own sentence, and the next one starts after the
        # full stop: joined any tighter it reads as one crammed list.
        while sentence.endswith(("،", " ")):
            sentence = sentence[:-1].rstrip()
        if not sentence.endswith("."):
            sentence += "."
        lines.append(f"{side}: {sentence}")
    if len(periods) != 1 or None in periods:
        return grounding.periods_disagree()
    return " و".join(lines)


def _number_sources_block(accepted: list[Any]) -> str:
    """What the model is told about the numbers it may use."""
    if not accepted:
        return (
            "مفيش جملة في النتايج بتقول الحاجة اللي السؤال بيسأل عنها بالظبط. "
            "فمتكتبش رقم ولا حقيقة محددة، وقول إنك لسه بتدور."
        )
    lines = ["الجمل اللي بتقول الحاجة اللي السؤال بيسأل عنها، والحقائق تيجي منها بس:"]
    for source in accepted[:4]:
        lines.append(f"- {source.sentence} ({source.domain})")
    return "\n".join(lines)


def _number_reply(
    reply: str,
    question: str,
    accepted: list[Any],
    results: list[dict[str, str]],
) -> str:
    """The last word on a price or time answer.

    With a number in it, the reply names the one source the number came
    from. Without one, the code answers from the accepted sentence itself
    rather than leaving the model's deflection standing; and with no
    accepted sentence at all, the honest line, plus the paid source if that
    is the only place the answer exists.
    """
    # One page's word for a price is not the price, and sources that do not
    # agree are not a reason to pick one. Either way: the honest line.
    known = bool(web_search.official_pages(question))
    if sourcing.disagreement(accepted) or not sourcing.answer_allowed(
        question, accepted, publisher_known=known
    ):
        logger.info("no source may carry this figure: honest line")
        paid_note = web_search.paid_source_line(results)
        honest = grounding.HONEST_UNCERTAIN
        return f"{honest} {paid_note}" if paid_note else honest

    # A price the question did not ask about is not part of the answer, and
    # quoting it back reads as if it were.
    reply = sourcing.answer_clause(reply, question)

    if re.search(r"[0-9\u0660-\u0669]", reply or ""):
        # Where the figure came from decides what the line may say. A number
        # he gave KEMET earlier is not a number a page confirmed, and the
        # guard lets it through because it is in his own words.
        stated = grounding.numbers_in(reply)
        from_sources = grounding.allowed_numbers(sourcing.sentences(accepted))
        if stated and not (stated & from_sources):
            # The figure is in neither a source nor his message. It came from
            # KEMET's own earlier reply, which the history window hands back
            # to the model, or from the model itself. Saying he said it is a
            # wrong attribution, and there is no way to count how often it
            # would happen, so the branch only speaks when he really said it.
            if not (stated & grounding.numbers_in(question)):
                logger.info(
                    "figure came from neither a source nor his message: honest line"
                )
                paid_note = web_search.paid_source_line(results)
                honest = grounding.HONEST_UNCERTAIN
                return f"{honest} {paid_note}" if paid_note else honest
            logger.info("figure came from his own words: no source named")
            return (
                f"{reply.rstrip().rstrip('.')} ({sourcing.OWN_WORDS_LINE})"
            )
        line = sourcing.naming_line(question, accepted)
        if line and line.split(": ")[-1] not in reply:
            reply = f"{reply.rstrip().rstrip('.')} ({line})"
        return reply

    built = sourcing.number_answer(question, accepted, publisher_known=known)
    if built:
        return built

    paid_note = web_search.paid_source_line(results)
    honest = grounding.HONEST_UNCERTAIN
    return f"{honest} {paid_note}" if paid_note else honest


def _looks_like_code_request(text: str | None) -> bool:
    lowered = (text or "").lower()
    return any(hint in lowered for hint in CODE_REQUEST_HINTS)


def _limit_to_one_step(reply: str) -> str:
    """Keep a code answer to the smallest step that can run.

    He asked for one step at a time; the model hands over whole programs.
    Trimming here is deterministic and cheap, and the trailing line invites
    the next step instead of dropping the thread.
    """
    lines = (reply or "").splitlines()
    if len([line for line in lines if line.strip()]) <= MAX_STEP_LINES:
        return reply
    kept = [line for line in lines if line.strip()][:MAX_STEP_LINES]
    return "\n".join(kept) + "\n\nجرب ده الأول وقولي النتيجة، وبعدها نكمل الخطوة اللي بعده."


_MIXED_SCRIPT = re.compile(
    r"[\u0621-\u064A]+[A-Za-z]+|[A-Za-z]+[\u0621-\u064A]+"
)
_ARABIC_PRODUCT_NAMES = {
    "netflix": "نتفليكس",
    "youtube": "يوتيوب",
    "spotify": "سبوتيفاي",
    "apple": "آبل",
    "shahid": "شاهد",
    "google": "جوجل",
}


def fix_mixed_script(text: str | None) -> str:
    """A product name written half in Arabic and half in Latin.

    The model produced "النتflix" for Netflix. A brand name inside Arabic
    text is rewritten to its Arabic form whenever the Latin part of the token
    is recognisable; every other Latin token is left exactly as it is, so
    code and file names survive.
    """
    def replace(match: re.Match) -> str:
        token = match.group(0)
        latin = re.sub(r"[^A-Za-z]", "", token).lower()
        if len(latin) < 3:
            return token
        for name, arabic in _ARABIC_PRODUCT_NAMES.items():
            if latin in name or any(
                latin[index:index + 3] in name for index in range(len(latin) - 2)
            ):
                return arabic
        return token

    return _MIXED_SCRIPT.sub(replace, text or "")


def clean_reply(text: str) -> str:
    """Telegram-ready prose: no markdown, no list markers, no source line."""
    body = _FENCE.sub("", _BOLD.sub("", text or ""))
    body = _SOURCE_LINE.sub("", body)
    body = _URL.sub("", body)
    lines = []
    for line in body.splitlines():
        stripped = _HEADING.sub("", _LIST_MARK.sub("", line.strip())).strip()
        if stripped:
            lines.append(stripped)
    return fix_mixed_script(" ".join(lines).strip())


def _setting(settings: Any, name: str, default: Any) -> Any:
    value = getattr(settings, name, default)
    return default if value is None else value



# مزوّدات رخيصة/مجانية تصلح للتحقيق من غير ما تاكل حصة الطالب.
PROBE_PROVIDERS = ("pollinations", "kilo", "horde", "ovh", "ollama-local")


def _has_two_figures(sentence: str) -> bool:
    """جملة فيها أكتر من رقم: سعر عادي وسعر خاص، أو رقمين لموديلين."""
    figures = re.findall(r"\d[\d,\.]*", grounding.normalise(sentence or ""))
    return len({figure.strip(".,") for figure in figures}) > 1


# أقل سعر معقول لجهاز، عشان رقم زي ٢٧٧٩ جنيه مايتقالش إنه سعر لابتوب.
# أرضية الفئة: أقل رقم معقول لتمن حاجة جديدة من الفئة دي في مصر. رقم أقل
# منها مش تمن، واقتباسه بيدّي الطالب سعر مستحيل. (١٨ ديسمبر ٢٠٢٦ — حملة
# الـ٢٠,٠٠٠: «Galaxy A55 بسعر 2,779 جنيه» كان بيعدي البوابة.)
_CATEGORY_FLOOR = {
    "لابتوب": 5000, "لاب توب": 5000, "لابتوبات": 5000, "laptop": 5000,
    "موبايل": 3000, "تليفون": 3000, "هاتف": 3000, "phone": 3000,
    "ايفون": 10000, "آيفون": 10000, "iphone": 10000, "galaxy": 5000,
    "شاشة": 4000, "شاشه": 4000, "monitor": 4000,
    "thinkpad": 8000, "macbook": 15000, "ultrabook": 8000,
}


# بيتبعت للموديل لما يرفض سؤال مش محتاج مصدر. مش بنلين قاعدة المصدر: بنقول
# له إن السؤال ده مش من نوع اللي محتاج مصدر أصلًا.
# سؤال بيرجّع لذاكرة: «قلتلى امبارح حاجة عن المذاكرة افتكرها؟». لو مفيش
# ذكرى حقيقية ولا كلام سابق، الرد الصح إنه يقول مفيش — مش إنه يخترع ذكرى
# تبان إنها من كلام الطالب. (١٨ ديسمبر ٢٠٢٦ — حملة الأسئلة: ادّعى ذكرى في
# محادثة جديدة ملهاش أي سابق.)
_ASKS_TO_RECALL = (
    "قلتلى", "قلت لي", "قلتلي", "قولتلى", "افتكر", "فاكر", "فاكرة",
    "بتفكر", "امبارح", "أمبارح", "قبل كده", "قبل كدا", "remember",
    "said yesterday", "what did i say",
)

MEMORY_NOTHING_LINE = (
    "مفيش عندي حاجة محفوظة عن الكلام ده، ومش هخترع ذكرى. "
    "قوليها تاني وأنا هفتكرها."
)


def _about_him(text: str | None) -> bool:
    """Is he asking about himself? Those are answered from memory, not a source."""
    from app import web_search

    import re as _re

    body = " ".join((text or "").lower().split())
    for token in _re.findall(r"[^\W_]+", body):
        forms = {token}
        for prefix in ("و", "ف", "ب", "ل", "ال", "وال", "بال", "فال"):
            if token.startswith(prefix) and len(token) > len(prefix) + 2:
                forms.add(token[len(prefix):])
        if forms & web_search._ABOUT_HIM_SET:
            return True
    return False


def _asks_to_recall(text: str | None) -> bool:
    low = " ".join((text or "").lower().split())
    return any(marker in low for marker in _ASKS_TO_RECALL)


LAST_APP_FAILURE: dict[str, object] = {}


def _note_app_failure(exc: BaseException) -> None:
    """Remember the last app-chat failure with where it came from."""
    import traceback

    frames = traceback.extract_tb(exc.__traceback__)[-4:]
    LAST_APP_FAILURE.clear()
    LAST_APP_FAILURE.update({
        "type": type(exc).__name__,
        "message": str(exc)[:300],
        "where": [f"{Path(fr.filename).name}:{fr.lineno}:{fr.name}" for fr in frames],
        "at": time.time(),
    })


QUOTA_GONE_LINE = (
    "خلصت الحصة اليومية بتاعتي من الموديلات المجانية، ومش هخترع رد. "
    "هشتغل تاني بعد ما الحصة تتجدد، ولو مستعجل جرّب تسألني حاجة بسيطة "
    "زي حساب أو تنظيم وقتك."
)

STUDY_UNSURE_LINE = (
    "مش متأكد من الإجابة دي، ومش هخمّن في المنهج. "
    "اسألني تاني بعد شوية أو راجعها مع المدرس."
)

APP_TROUBLE_LINE = (
    "حصلت مشكلة عندي وأنا بجهّز الرد، ومش هخترع رد عشان أمشي. "
    "جرّب تاني بعد شوية."
)

DIRECT_ANSWER_INSTRUCTION = (
    "السؤال ده مش محتاج مصدر: جاوب من معرفتك مباشرة. "
    "لو هو نكتة قول نكتة، ولو معنى كلمة اشرحه، ولو قاعدة أو صيغة اكتبها. "
    "متقولش «دورت وملقيتش مصدر» ومتسألش عن مصدر."
)


# نص الرفض اللي معناه «المخصص اليومي خلص» — مش أي 429. جيميناي بيرد 429
# على RPM كمان، وقفله لليوم كله كان هيضيّع مزوّد شغال.
_DAY_EXHAUSTED_MARKERS = (
    "daily free allocation", "requests per day", "per day (rpd)", "rpd",
    "daily quota", "daily limit", "free limit reached", "daily allocation",
)


def _looks_like_daily_exhaustion(message: str) -> bool:
    low = " ".join(str(message or "").lower().split())
    return any(marker in low for marker in _DAY_EXHAUSTED_MARKERS)


def _provider_timeout(remaining: float, providers_left: int,
                      ceiling: float = 12.0) -> float:
    """مهلة المزوّد الواحد: نصيبه من الوقت الباقي، مش نص الميزانية كلها.

    ١٨ ديسمبر ٢٠٢٦: مزوّد واحد بيسحب كان بياخد ١٢ ثانية من ٤٥، ولو اتنين
    كده الوقت بيخلص والتلاتة اللي بعده بيتسابوا من غير محاولة. النصيب
    بيتقسم على عدد المزوّدين اللي لسه مااتجربوش، بسقف ١٢ ثانية وأرضية
    ٥ ثواني (أرضية أقل من كده بتقطع إجابة عادية في نصها).
    """
    share = float(remaining) / max(1, int(providers_left))
    return max(5.0, min(float(ceiling), share))


def _chain_for_account(chain: list, probe_account: bool) -> list:
    """حساب التحقيق مايلمسش horde، حتى لو طلب السلسلة الحقيقية.

    ١٨ ديسمبر ٢٠٢٦ — قرار الوالد: horde هو المزوّد الوحيد اللي كان بيرد
    فعلًا (٢.٥ ثانية)، وسقفه المرفوع مخصص لرسايل أحمد الحقيقية. «الحملة
    تتقفل على horde نهائي».
    """
    if not probe_account:
        return list(chain)
    return [entry for entry in chain if getattr(entry, "key", "") != "horde"]


def _category_floor(question: str) -> int:
    low = (question or "").lower()
    for word, floor in _CATEGORY_FLOOR.items():
        if word in low:
            return floor
    return 0


def _family_tokens(question: str) -> list[str]:
    """أسماء لاتينية في السؤال زي IdeaPad وSlim — لازم تبان في الاقتباس."""
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", question or "")
    seen: list[str] = []
    for token in tokens:
        low = token.lower()
        if low not in seen:
            seen.append(low)
    return seen


# جمل التقسيط مش سعر: «valU ادفع ٢٩٠٠٠ جنيه/شهر» رقمه مش تمن الجهاز.
_INSTALMENT_MARKERS = ("شهر", "شهري", "شهريا", "شهريًا", "قسط", "أقساط",
                       "اقساط", "valu", "month", "monthly", "installment")


def _quote_is_about_the_asked_product(source: Any, question: str) -> bool:
    """الجملة لازم تكون عن نفس الموديل، ورقمها معقول لفئته."""
    sentence = str(getattr(source, "sentence", "") or "")
    low_sentence = sentence.lower()
    if any(marker in low_sentence for marker in _INSTALMENT_MARKERS):
        return False
    haystack = (sentence + " " + str(getattr(source, "url", "") or "")).lower()
    for token in _family_tokens(question):
        if token not in haystack:
            return False
    floor = _category_floor(question)
    if floor:
        figures = [int(re.sub(r"[^0-9]", "", f) or 0)
                   for f in re.findall(r"\d[\d,\.]*", grounding.normalise(sentence))]
        figures = [f for f in figures if f]
        if figures and max(figures) < floor:
            return False
    return True


def _quote_source_line(accepted: list[Any], question: str = "") -> str | None:
    """الجملة المقتبسة مع مصدرها ولينكها، أو None لو مفيش مصدر مقبول."""
    for source in accepted or []:
        if question and not _quote_is_about_the_asked_product(source, question):
            continue
        sentence = " ".join(str(getattr(source, "sentence", "") or "").split())
        url = str(getattr(source, "url", "") or "").strip()
        domain = str(getattr(source, "domain", "") or "").strip()
        if sentence and url:
            where = domain or url.split("//")[-1].split("/")[0]
            # من غير https:// عشان تنظيف الرد بيشيل الروابط الكاملة،
            # واللينك لازم يوصل للطالب. (١٨ ديسمبر ٢٠٢٦)
            link = url.replace("https://", "").replace("http://", "")
            return f"لقيت السعر ده عند {where}: «{sentence}»\n{link}"
    return None


def _question_key(question: str) -> str:
    """A delivery key for a question that is the same in every process.

    Python's hash() for a string is randomised per process, so a key built
    from it changes on every restart: the same follow-up for the same
    question would then be a new message instead of the one already sent.
    A digest of the question is stable, which is what a delivery key has to
    be.
    """
    cleaned = " ".join((question or "").split())
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]


async def _shadow_tool_choice(service, question: str, provider: str, owner_id) -> None:
    """يقيس اختيار الأداة في الخلفية: إيه اللي الموديل اختاره، وإيه اللي
    heuristic اختاره. مابينفّذش أي أداة، وأي فشل بيتسجل وبيخلص.
    (١٩ ديسمبر ٢٠٢٦ — فكرة gpt-researcher: خطوة اختيار مستقلة قبل التنفيذ.)
    """
    try:
        from app import tool_executor, tool_intent
        from app.brain import tool_choice

        tools = [spec for spec in tool_executor.TOOLS.values() if spec.read_only]
        picked = await tool_choice.choose(service.client(), question, tools)
        heuristic = tool_intent.detect(question)
        heuristic_name = heuristic[0] if heuristic else None
        logger.info(
            "tool_choice shadow picked=%s heuristic=%s provider=%s",
            picked,
            heuristic_name,
            provider,
        )
        # السطر في اللوج لوحده مش قياس: القرار بيتخزن عشان يتقرا بعدين.
        from app.db import SessionFactory

        async with SessionFactory() as shadow_session:
            await tool_choice.ensure_table(shadow_session)
            await tool_choice.record(
                shadow_session,
                owner_id=str(owner_id),
                question=question,
                picked=picked,
                heuristic=heuristic_name,
                provider=provider,
            )
    except Exception as exc:  # noqa: BLE001 — قياس في الخلفية مايكسرش حاجة
        logger.info("tool_choice shadow failed: %s", type(exc).__name__)


class BrainService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Any,
        client: OpenAIChatClient | None = None,
    ):
        self.session = session
        self.settings = settings
        self._client = client

    # -----------------------------------------------------------------
    # Configuration
    # -----------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        configured = bool(
            str(_setting(self.settings, "llm_api_key", "")).strip()
            and str(_setting(self.settings, "llm_model", "")).strip()
            and str(_setting(self.settings, "llm_base_url", "")).strip()
        )
        if configured:
            return True
        # أي مزوّد شغال من السجل بيكفي — حتى اللي بلا مفتاح (Pollinations)،
        # فالشات مابيقولش «محتاج مفتاح» وهو قادر يرد.
        try:
            from app import model_registry

            return bool(model_registry.usable())
        except Exception:  # noqa: BLE001
            return False

    async def _apply_owner_config(self, owner_id: UUID) -> None:
        """
        Use the endpoint and key saved on the settings screen, if any, so a
        change takes effect on the next message without a restart. A client
        injected by a caller (tests) is left alone.
        """
        if self._client is not None:
            return
        try:
            from app.settings_repository import SettingsRepository

            self.settings = await SettingsRepository(
                self.session, app_settings=self.settings
            ).merged_settings(owner_id)
        except Exception as exc:  # settings must never block a reply
            logger.warning("owner brain settings unavailable: %s", type(exc).__name__)

    def client(self):
        if self._client is None:
            # مفيش إعدادات محفوظة؟ نستخدم أول مزوّد شغال من السجل.
            from app import model_registry

            if not str(_setting(self.settings, "llm_api_key", "")).strip():
                chain = model_registry.usable()
                # مزوّد مش جاهز مش سبب يوقّع الرد: كلاودفلير بلا حساب بيرمي
                # ProviderNotConfigured وقت البناء، وكان الاستثناء ده بيوصل
                # للمستخدم كـ failed بعد ٢٦ ثانية. (١٨ ديسمبر ٢٠٢٦)
                for entry in chain:
                    try:
                        self._client = model_registry.build(entry)
                        return self._client
                    except Exception as exc:  # noqa: BLE001 — جرّب اللي بعده
                        logger.warning(
                            "provider %s not buildable: %s",
                            getattr(entry, "key", "?"), type(exc).__name__,
                        )
                        continue
            self._client = OpenAIChatClient(
                base_url=str(_setting(self.settings, "llm_base_url", "")),
                api_key=str(_setting(self.settings, "llm_api_key", "")),
                model=str(_setting(self.settings, "llm_model", "")),
                timeout_seconds=float(
                    _setting(self.settings, "llm_timeout_seconds", 25.0)
                ),
                max_tokens=int(
                    _setting(self.settings, "llm_max_tokens", 700)
                ),
                temperature=float(
                    _setting(self.settings, "llm_temperature", 0.4)
                ),
            )
        return self._client

    def _settings_client(self):
        """عميل الإعدادات المحفوظة، مبني من غير ما يتخزن في `_client`.

        ١٩ ديسمبر ٢٠٢٦: `client()` بيحفظ العميل في `self._client`، و`_complete`
        بيرجّعه على طول لو موجود — يعني أول محاولة بمفتاح محفوظ كانت بتخلي
        كل نداء موديل بعده في نفس الطلب يروح لنفس المفتاح المرفوض، من غير
        سلسلة ولا احتياطي. («اعملي تطبيق آلة حاسبة» رد «حصلت مشكلة عندي»
        والسبب groq RPD.)
        """
        return OpenAIChatClient(
            base_url=str(_setting(self.settings, "llm_base_url", "")),
            api_key=str(_setting(self.settings, "llm_api_key", "")),
            model=str(_setting(self.settings, "llm_model", "")),
            timeout_seconds=float(
                _setting(self.settings, "llm_timeout_seconds", 25.0)
            ),
            max_tokens=int(_setting(self.settings, "llm_max_tokens", 700)),
            temperature=float(_setting(self.settings, "llm_temperature", 0.4)),
        )

    async def _complete(
        self, messages, *, budget_seconds: float = 45.0,
        question: str | None = None, max_tokens: int | None = None,
    ) -> str:
        """الرد من أول مزوّد بيرد، مش من أول مزوّد في السلسلة.

        ١٨ ديسمبر ٢٠٢٦: العميل كان بيتبني من `chain[0]` مرة واحدة، فمزوّد
        واحد واقع أو واصل السقف كان معناه إن المساعد كله واقع — «مش قادر
        أجهّز رد دلوقتي» من غير أي محاولة للمزوّد اللي بعده.
        """
        from app.brain.client import BrainError

        if self._client is not None:
            return await self._client.complete(messages)

        import asyncio as _asyncio

        from app import model_registry
        from app.probe import PROBE

        failures: list[str] = []
        loop = _asyncio.get_running_loop()
        deadline = loop.time() + float(budget_seconds)
        from app.probe import PROBE_REAL_CHAIN

        probe_mode = bool(PROBE.get()) and not PROBE_REAL_CHAIN.get()
        # سؤال المنهج مايتجاوزش مسار الدراسة: مفتاح الحساب المحفوظ كان بيرد
        # قبل المسار، فسؤال النحو كان ممكن يتجاوب من موديل مااتفحصش.
        # (١٨ ديسمبر ٢٠٢٦)
        from app.brain.study_lane import is_study_question

        study = is_study_question(question)
        # المزوّد اللي خلص سقفه اليومي بيتشال من السلسلة قبل ما نبعتله.
        # ١٨ ديسمبر ٢٠٢٦: horde وصل 65/50 واتسجل عليه daily_cap، وآخر ١٢
        # سؤال اتردوا منه برضه، لأن السلسلة كانت بتتبني من usable() اللي
        # مابتنظرش للسقف خالص.
        from app import provider_quota

        usable_now = await provider_quota.filter_chain(
            self.session, model_registry.usable())
        if probe_mode:
            # تحقيق من حساب اختبار ماياخدش من مزوّدات الطالب: بنجرّب الرخيص
            # الأول، والسلسلة العادية تبقى احتياطي. (١٨ ديسمبر ٢٠٢٦)
            chain = [entry for entry in usable_now
                     if entry.key in PROBE_PROVIDERS]
            chain += [entry for entry in usable_now
                      if entry.key not in PROBE_PROVIDERS]
        else:
            chain = usable_now
        from app.probe import PROBE_ACCOUNT

        chain = _chain_for_account(chain, PROBE_ACCOUNT.get())
        if (
            not study
            and not probe_mode
            and str(_setting(self.settings, "llm_api_key", "")).strip()
        ):
            # مفتاح متظبّط بإيد صاحب الحساب: بنجرّبه الأول، وبنسجّل رفضه،
            # وبعدها بنكمل على السلسلة بدل ما المساعد يقف.
            # (١٨ ديسمبر ٢٠٢٦)
            try:
                return await _asyncio.wait_for(
                    self._settings_client().complete(messages),
                    # الإعدادات المحفوظة الأول بس بمهلة قصيرة: مفتاح قديم
                    # بيسحب كان بيضيف ٢٥ ثانية لكل رد قبل ما السلسلة ترد.
                    # المفتاح المحفوظ ٤ ثواني مش ٨: هو أول محاولة بس، والسلسلة
                    # وراه. (١٨ ديسمبر ٢٠٢٦)
                    timeout=max(3.0, min(4.0, (deadline - loop.time()) / 6)),
                )
            except (BrainError, _asyncio.TimeoutError) as exc:
                failures.append(f"settings: {exc or 'timeout'}")
        # سؤال في المنهج: بيتجاوب من موديل عدّى فحص النحو بس. لو مفيش واحد
        # منهم متاح، بيقول إنه مش متأكد بدل ما يخمّن إعراب غلط على منهجه.
        # (١٨ ديسمبر ٢٠٢٦)
        if study:
            lane_deadline = loop.time() + 8.0
            for entry, model in model_registry.study_attempts():
                remaining = min(lane_deadline, deadline) - loop.time()
                if remaining <= 1.0:
                    break
                try:
                    lane_client = model_registry.build_model(entry, model)
                except Exception as exc:  # noqa: BLE001
                    failures.append(f"{entry.key}/{model}: {type(exc).__name__}")
                    continue
                try:
                    # سقف قصير للمسار: موديل بطيء في المنهج بيخلّي الطالب
                    # مستني نص دقيقة عشان يسمع «مش متأكد». (١٨ ديسمبر ٢٠٢٦)
                    lane_answer = await _asyncio.wait_for(
                        lane_client.complete(messages),
                        timeout=max(2.0, min(6.0, remaining)),
                    )
                    model_registry.note_ok(entry.key, model)
                    return lane_answer
                except (BrainError, _asyncio.TimeoutError) as exc:
                    failures.append(f"{entry.key}/{model}: {exc or 'timeout'}")
                    continue
            return STUDY_UNSURE_LINE

        for position, entry in enumerate(chain):
            try:
                client = model_registry.build(entry)
                if max_tokens:
                    # ملف HTML كامل مش رد قصير: ٧٠٠ توكن بتقطع الصفحة في
                    # نصها. السقف بيتحدد للتيرن ده بس. (١٩ ديسمبر ٢٠٢٦)
                    client.max_tokens = int(max_tokens)
            except Exception as exc:  # noqa: BLE001 — مزوّد مش جاهز
                failures.append(f"{entry.key}: {type(exc).__name__}")
                continue
            remaining = deadline - loop.time()
            if remaining <= 1.0:
                failures.append(f"{entry.key}: skipped, out of time")
                continue
            try:
                # سقف لكل مزوّد ولمجموع السلسلة: مزوّد بيسحب دقيقة كان
                # بيخلّي الرد يبان معلّق للطالب. (١٨ ديسمبر ٢٠٢٦)
                answer = await _asyncio.wait_for(
                    client.complete(messages),
                    # سقف ١٢ ثانية للمزوّد الواحد مش ٢٥: الـ٢٥ كانت بتخلّي
                    # سؤال واحد ياخد ٢٥ ثانية لما مزوّد بيسحب، والسلسلة عندها
                    # أربعة غيره. (١٨ ديسمبر ٢٠٢٦)
                    timeout=_provider_timeout(
                        remaining, len(chain) - position,
                        # تيرن بيطلب كود كامل (ملف تطبيق) محتاج وقت أطول من
                        # ١٢ ثانية للمزوّد، وإلا الرد بيتقطع قبل ما يخلص.
                        # (١٩ ديسمبر ٢٠٢٦)
                        ceiling=45.0 if (max_tokens or 0) > 2000 else 12.0,
                    ),
                )
                model_registry.note_ok(entry.key, getattr(client, "model", ""))
                # الرد اللي خرج بيتحسب على سقف المزوّد، عشان الحصة اليومية
                # تتحرك فعلًا وتقف عند حدها. (١٨ ديسمبر ٢٠٢٦)
                try:
                    from app import provider_quota

                    await provider_quota.consume(self.session, entry.key)
                except Exception:  # noqa: BLE001 — العدّاد مايمنعش الرد
                    # معاملة واقعة بتفضل مسمومة، وأول كتابة بعدها بترمي
                    # InFailedSqlTransaction. الـrollback بيمنع ده.
                    logger.warning("provider usage not counted: %s", entry.key)
                    try:
                        await self.session.rollback()
                    except Exception:  # noqa: BLE001
                        logger.warning("rollback after usage failure failed")
                return answer
            except (BrainError, _asyncio.TimeoutError) as exc:
                failures.append(f"{entry.key}: {exc or 'timeout'}")
                # السجل لازم يتعلم: مزوّد رفض بـ429 بيتشال من السلسلة شوية،
                # وإلا كل سؤال بيعيد نفس المحاولة الفاشلة.
                model_registry.record(
                    entry.key, False, getattr(exc, "status_code", None))
                # مزوّد قال إن مخصصه اليومي خلص: يتقفل لباقي اليوم. السلسلة
                # كانت بترجعله كل سؤال وتدفع ١٢ ثانية أو محاولة ميتة كل مرة
                # (كلاودفلير: ١٩١/٤٥٠ في عدّادنا و«الـ١٠٠٠٠ نيورون خلصت»
                # عندهم). (١٩ ديسمبر ٢٠٢٦)
                if _looks_like_daily_exhaustion(str(exc)):
                    model_registry.block_for_the_day(entry.key, str(exc))
                continue
        # مفيش مزوّد رد. لو السبب إن الحصص اليومية خلصت، الطالب لازم يقرا
        # جملة عن الحصة النهاردة، مش خطأ مزوّد ولا «مشكلة عندي». الفرق
        # بينهم إن السلسلة كلها بقت فاضية بعد استبعاد اللي خلص سقفه.
        try:
            from app import provider_quota

            left = await provider_quota.filter_chain(
                self.session, model_registry.usable())
        except Exception:  # noqa: BLE001 — الفحص ده مايخلّيش الرد يقع
            left = list(chain)
        if not left:
            return QUOTA_GONE_LINE
        raise BrainError(
            "كل المزوّدين رفضوا: " + (" | ".join(failures) or "مفيش مزوّد متاح")
        )

    @property
    def _history_turns(self) -> int:
        return int(_setting(self.settings, "brain_history_turns", 8))

    @property
    def _history_token_budget(self) -> int:
        return int(_setting(self.settings, "brain_history_token_budget", 1500))

    @property
    def _memory_items(self) -> int:
        return int(_setting(self.settings, "brain_memory_items", 8))

    @property
    def _extracts_memory(self) -> bool:
        return bool(_setting(self.settings, "llm_extract_memory", True))

    # -----------------------------------------------------------------
    # Entry points
    # -----------------------------------------------------------------

    async def draft_for_inbound(
        self,
        *,
        account: dict[str, Any],
        recipient_id: Any,
        inbound_text: str | None,
        provider_message_id: str,
        provider: str = "whatsapp",
        reply_as_voice: bool = False,
    ) -> dict[str, Any]:
        """
        Draft a reply to a message that just arrived.

        The idempotency key is derived from the provider message id, so a
        Meta retry of the same inbound message can never create a second
        draft for it.

        With KEMET_UNIFIED_CHANNELS on, the message joins a turn shared by
        every surface of the same person: the question is answered once and
        the answer is drafted for each of that person's channels.
        """
        owner_id = UUID(str(account["owner_id"]))
        await self._apply_owner_config(owner_id)

        if not self.enabled:
            return {"status": "disabled"}

        connector_account_id = UUID(str(account["id"]))
        text_body = (inbound_text or "").strip()

        if not text_body:
            return {"status": "skipped", "reason": "empty"}

        # A flood spends model credit and search quota, and a retry loop can
        # do it without anyone deciding to. The message itself is already
        # recorded; this only stops it being answered.
        if not rate_limit.allow(
            f"owner:{owner_id}", rate_limit.limit_for(self.settings)
        ):
            # Over the budget is not the same as gone: he gets a short line
            # decided here, so a burst never looks like a dead bot. No model
            # call is made for it, so the budget still holds.
            if not rate_limit.notice_allowed(f"owner:{owner_id}"):
                # The burst continues: say nothing more to a provider that is
                # already struggling with it.
                logger.info("turn budget used: the short line was already sent")
                return {"status": "skipped", "reason": "rate_limited"}
            logger.info("turn budget used for this owner: short line instead")
            draft = await self._create_draft(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                text_body=RATE_LIMIT_NOTICE,
                idempotency_key=f"brain:{provider}:{provider_message_id}",
            )
            if draft.get("status") == "failed":
                return draft
            await self._auto_approve_own_chat(draft, recipient_id=recipient_id)
            return {"status": "drafted", "reply": RATE_LIMIT_NOTICE, **draft}

        # لو الرسالة طلب بناء تطبيق، بنبني الملف قبل ما نجاوب أي حاجة.
        # (١٩ ديسمبر ٢٠٢٦ — البناء بقى في القناة زي ما هو في تطبيق الشات.)
        built = await self._app_build_for_channel(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            inbound_text=text_body,
            provider_message_id=provider_message_id,
        )
        if built is not None:
            return built

        if text_body in MEDIA_LABELS:
            notice = MEDIA_NOTICES[text_body]
            draft = await self._create_draft(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                text_body=notice,
                idempotency_key=f"media:{provider}:{provider_message_id}",
            )
            if draft.get("status") == "failed":
                return draft
            await self._auto_approve_own_chat(draft, recipient_id=recipient_id)
            await self._remember_turn(
                owner_id=owner_id,
                text_body=text_body,
                provider=provider,
                recipient_id=recipient_id,
                    message_id=provider_message_id,
                )
            return {"status": "drafted_media", "reply": notice, **draft}

        # An image request is answered with an image, when the owner has
        # turned that on. Off by default, so nothing changes for anyone who
        # has not asked for it.
        if image_gen.enabled(self.settings) and image_gen.looks_like_image_request(
            text_body
        ):
            image_draft = await self._image_draft(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                text_body=text_body,
                idempotency_key=f"image:{provider}:{provider_message_id}",
            )
            if image_draft is not None:
                await self._auto_approve_own_chat(
                    image_draft, recipient_id=recipient_id
                )
                await self._remember_turn(
                    owner_id=owner_id,
                    text_body=text_body,
                    provider=provider,
                    recipient_id=recipient_id,
                        message_id=provider_message_id,
                    )
                return {"status": "drafted_image", **image_draft}


        unified_mode = unified.enabled(self.settings)
        turn_id: str | None = None
        db_started = timing.now_ms()

        if unified_mode:
            try:
                person_id = await unified.person_for_recipient(
                    self.session,
                    owner_id=owner_id,
                    recipient_id=recipient_id,
                )
                if person_id is None:
                    unified_mode = False
                else:
                    turn = await unified.open_or_new_turn(
                        self.session,
                        owner_id=owner_id,
                        person_id=person_id,
                        text_body=text_body,
                        provider=provider,
                    )
                    await unified.attach_inbound_turn(
                        self.session,
                        connector_account_id=connector_account_id,
                        provider_message_id=provider_message_id,
                        turn_id=turn.get("id"),
                    )
                    await self.session.commit()

                    if turn.get("duplicate"):
                        # The same question already arrived on another surface
                        # inside the dedupe window: one answer, not two.
                        return {
                            "status": "skipped",
                            "reason": "duplicate_turn",
                            "turn_id": turn.get("id"),
                        }

                    turn_id = turn.get("id")
                    if turn_id:
                        # The wait before the turn existed, then the setup
                        # work that made it. Both are measured only when
                        # there is a turn to put them on.
                        arrived = timing.take_arrival()
                        if arrived is not None:
                            timing.add(
                                turn_id,
                                "queue_ms",
                                timing.now_ms() - arrived,
                            )
                        timing.add(
                            turn_id,
                            "db_ms",
                            timing.now_ms() - db_started,
                        )
            except Exception as exc:  # the reply must still go out
                logger.warning(
                    "unified turn setup failed, answering per channel: %s",
                    type(exc).__name__,
                )
                try:
                    await self.session.rollback()
                except Exception:  # pragma: no cover - rollback is best effort
                    logger.warning("rollback after turn setup failure failed")
                unified_mode = False
                turn_id = None

        # Where did that figure come from? Answered from the stored ledger
        # rows alone: no model call, nothing said that was not on the page.
        source_reply = await self._maybe_answer_provenance(
            owner_id=owner_id, text_body=text_body, turn_id=turn_id
        )
        if source_reply:
            delivery = await self._deliver_reply(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                text_body=source_reply,
                idempotency_key=f"brain:{provider}:{provider_message_id}",
                turn_id=turn_id,
                unified_mode=unified_mode,
            )
            await self._remember_turn(
                owner_id=owner_id,
                text_body=text_body,
                provider=provider,
                recipient_id=recipient_id,
                message_id=provider_message_id,
            )
            await self._close_turn(turn_id, delivery, source_reply)
            return {
                "status": "drafted_provenance",
                "reply": source_reply,
                **delivery,
            }

        # A reminder he asked for in plain language is stored and answered
        # without the model, because the confirmation has to name the time he
        # will actually be reminded at.
        reminder_reply = await self._maybe_create_reminder(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=text_body,
            provider_message_id=provider_message_id,
        )
        if reminder_reply:
            delivery = await self._deliver_reply(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                text_body=reminder_reply,
                idempotency_key=f"brain:{provider}:{provider_message_id}",
                turn_id=turn_id,
                unified_mode=unified_mode,
            )
            await self._remember_turn(
                owner_id=owner_id,
                text_body=text_body,
                provider=provider,
                recipient_id=recipient_id,
                    message_id=provider_message_id,
                )
            await self._close_turn(turn_id, delivery, reminder_reply)
            return {
                "status": "drafted_reminder",
                "reply": reminder_reply,
                **delivery,
            }

        # Memory is written before the model call: what the person said is
        # worth keeping even when the provider is down.
        memory_started = timing.now_ms()
        fresh_memory = await self._remember_turn(
            owner_id=owner_id,
            text_body=text_body,
            provider=provider,
            recipient_id=recipient_id,
            message_id=provider_message_id,
            turn_id=turn_id,
        )
        timing.add(turn_id, "db_ms", timing.now_ms() - memory_started)

        # A greeting gets a greeting, decided in code. Left to the model it
        # answered "السلام عليكم" with an offer to explain the greeting.
        if _looks_like_greeting(text_body):
            reply = _greeting_reply(text_body)
        else:
            try:
                reply = await self._ask(
                    owner_id=owner_id,
                    connector_account_id=connector_account_id,
                    recipient_id=recipient_id,
                    inbound_text=text_body,
                    provider=provider,
                    turn_id=turn_id,
                )
            except BrainNotConfigured:
                await self._close_turn(turn_id, None, None, status="failed")
                return {"status": "disabled"}
            except BrainError as exc:
                logger.warning("brain draft failed: %s", redact.scrub(exc))
                await self._close_turn(turn_id, None, None, status="failed")
                return {"status": "failed", "error": str(exc)}

        if (
            fresh_memory
            and self._extracts_memory
            and len(text_body) >= MIN_TEXT_FOR_EXTRACTION
            and not _asks_about_the_service(text_body)
        ):
            await self._extract_facts(
                owner_id=owner_id,
                text_body=text_body,
                provider=provider,
                recipient_id=recipient_id,
                message_id=provider_message_id,
            )

        reply = reply.strip()

        # كاش الإجابات كان بيتقاس في شات التطبيق بس، وأسئلة تيليجرام مكانت بتتسجل خالص — فشريحة صاحب الحساب كانت صفر لأنها مش مقاسة، مش لأن مفيش تكرار (١٩ ديسمبر ٢٠٢٦)
        if text_body.strip():
            try:
                from app.db import SessionFactory
                from app.brain import answer_cache as _answer_cache
                from app.brain import rag_chat as _rag_subject

                async with SessionFactory() as _cache_session:
                    await _answer_cache.log_lookup(
                        _cache_session,
                        owner_id,
                        text_body,
                        subject=_rag_subject.subject_of(text_body),
                    )
            except Exception:  # noqa: BLE001
                # قياس مايكسرش رد
                pass

        # خطوة اختيار الأدوات (فكرة gpt-researcher، Apache-2.0): بتشتغل في
        # الخلفية على عينة من التيرنات، فبتتقاس من غير ما تزوّد زمن أي رد،
        # ومابتشغّلش أي أداة — القرار بس. (١٩ ديسمبر ٢٠٢٦)
        try:
            from app.brain import tool_choice

            if tool_choice.sampled(text_body):
                asyncio.create_task(
                    _shadow_tool_choice(self, text_body, provider, owner_id)
                )
        except Exception:  # noqa: BLE001 — قياس مايكسرش رد
            pass

        # The marker is the model's own judgment that this inbound needs no
        # words, and the model is the only component that read the message,
        # so it is honoured before anything can rewrite it. An empty or
        # unusable reply is a different thing: that is a failed generation,
        # and that is what the fallback is for.
        if reply.startswith(NO_REPLY_MARKER):
            # The model read the message and chose silence. That is a
            # finished turn, not a failed one: recording it as failed poisons
            # the first-send-failure counter and leaves the retry path with
            # nothing that says this inbound was already handled.
            await self._close_turn(turn_id, None, None, status="skipped")
            return {"status": "skipped", "reason": "no_reply"}

        if _looks_like_code_request(text_body):
            reply = _limit_to_one_step(reply)

        reply = clean_reply(reply)

        # A reply that says something was done has to have a tool behind it.
        # This path has no tools: the bank, the calculator and the search are
        # other paths, so a claim here is the model talking.
        from app import agent_loop

        reply, claim_backed = agent_loop.verify(reply, [])
        if not claim_backed:
            logger.info("agent loop: an action claim with no tool behind it")

        # Companion layer: formatting only, and the same string comes back
        # while KEMET_COMPANION is off. The mood update is best effort.
        reply = companion.apply(reply, settings=self.settings)
        await companion.observe(
            self.session,
            person_key=companion.person_key_for(provider, str(recipient_id)),
            owner_id=owner_id,
            user_text=text_body,
            source_message_id=provider_message_id,
            settings=self.settings,
        )

        if not reply:
            # Silence from a failed generation reads as a dead bot. A human
            # message always gets words, and _fallback_reply always returns
            # words, so this is the last word on the reply: there is no
            # empty-reply path past it.
            reply = _fallback_reply(text_body)

        idempotency_key = f"brain:{provider}:{provider_message_id}"

        # A voice note is answered with a voice note on Telegram. One answer
        # delivered on every surface is text, because only Telegram can carry
        # a voice note of ours.
        if reply_as_voice and not unified_mode:
            voice_draft = await self._voice_draft(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                text_body=reply[:MAX_REPLY_CHARACTERS],
                idempotency_key=idempotency_key,
            )
            if voice_draft is not None:
                await self._auto_approve_own_chat(
                    voice_draft, recipient_id=recipient_id
                )
                return {"status": "drafted_voice", "reply": reply, **voice_draft}

        delivery = await self._deliver_reply(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=reply[:MAX_REPLY_CHARACTERS],
            idempotency_key=idempotency_key,
            turn_id=turn_id,
            unified_mode=unified_mode,
        )

        if delivery.get("status") == "failed":
            # The turn is finished - the retry must not loop on a send that
            # will never work - but a reply that failed is not silent: it is
            # logged at WARNING with what failed, so an operator sees it in
            # the deployment log without opening the conversation view. The
            # row stays 'failed' in the outbox, which is where the
            # conversation view shows it.
            logger.warning(
                "reply failed to send: outbox=%s provider=%s reason=%s",
                delivery.get("outbox_id"),
                provider,
                redact.scrub(str(delivery.get("error") or "unknown")),
            )
            await self._close_turn(turn_id, None, None, status="failed")
            return delivery

        await self._close_turn(turn_id, delivery, reply[:MAX_REPLY_CHARACTERS])
        # One write for the whole turn, after the reply is safely drafted.
        await timing.flush(self.session, turn_id)

        return {"status": "drafted", "reply": reply, **delivery}

    async def _maybe_create_reminder(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        text_body: str,
        timezone_name: str = "Africa/Cairo",
        provider_message_id: str | None = None,
    ) -> str | None:
        """Store a reminder he asked for in plain language, and say when.

        Returns the confirmation line, or None when this is not a reminder
        or the time could not be read (the model then answers normally).
        """
        from datetime import datetime, timezone as _tz

        from app.reminder_intent import ReminderIntentError, parse_reminder
        from app.reminders import ReminderRepository, get_zone

        try:
            zone = get_zone(timezone_name)
        except Exception:
            return None
        now_local = datetime.now(zone)
        try:
            intent = parse_reminder(text_body, now=now_local)
        except ReminderIntentError:
            return None
        if intent is None:
            return None

        repository = ReminderRepository(self.session)
        try:
            await repository.create(
                owner_id=owner_id,
                recipient={
                    "id": recipient_id,
                    "connector_account_id": connector_account_id,
                    "provider": provider,
                },
                message=intent.message,
                anchor_local=intent.anchor_local,
                kind=intent.recurrence_kind,
                interval_minutes=intent.interval_minutes,
                timezone_name=timezone_name,
                now=datetime.now(_tz.utc),
                source_message_id=provider_message_id,
            )
            await self.session.commit()
        except Exception as exc:  # a bad time must never break the reply
            logger.warning("reminder create failed: %s", redact.scrub(exc))
            await self.session.rollback()
            return None

        when = intent.anchor_local.strftime("%H:%M")
        if intent.recurrence_kind == "daily":
            return f"تمام، هفكرك كل يوم الساعة {when}: {intent.message}"
        if intent.recurrence_kind == "interval":
            return f"تمام، هفكرك كل {intent.interval_minutes} دقيقة: {intent.message}"
        return f"تمام، هفكرك الساعة {when}: {intent.message}"

    async def _image_answer_in_app(
        self,
        *,
        owner_id: UUID,
        conversation_id: UUID,
        inbound_text: str,
    ) -> dict[str, Any] | None:
        """صورة مرسومة كرسالة في المحادثة، أو None لو مش طلب رسم.

        الصورة بتتحفظ في مخزن الوسائط، والرسالة بتشيل `delivery_note` فيه
        معرّفها عشان الواجهة تعرضها. أي فشل بيرجّع None فيكمل الرد العادي —
        الرسم مايوقفش الرد أبدًا.
        """
        from app import image_gen
        from app.media import MediaError, MediaStore

        if not image_gen.enabled(self.settings):
            return None
        if not image_gen.looks_like_image_request(inbound_text):
            return None
        try:
            generated, spec = await image_gen.generate_for_text(
                inbound_text, settings=self.settings
            )
        except image_gen.ImageRefused as exc:
            body = exc.reason_ar
            media_id = None
        except Exception as exc:  # noqa: BLE001 — الرسم مايوقفش الرد
            # مش «نسيبه يكمل رد عادي»: الطالب طلب صورة، والرد العادي بيوصف
            # له صورة مش موجودة. بنقول الحقيقة في سطر عربي بدل الوصف.
            # (١٩ ديسمبر ٢٠٢٦ — «ارسملي قطة» رجع وصف بالكلام.)
            logger.info("app image reply failed: %s: %s",
                        type(exc).__name__, exc)
            body = ("مش قادر أرسم دلوقتي — مولّد الصور مش متاح في اللحظة دي. "
                    "جرّب تاني بعد شوية، وأنا هرسمها لك.")
            media_id = None
            note = {"kind": "image_refused"}
        else:
            try:
                record = await MediaStore(
                    self.session, data_dir=self.settings.data_dir
                ).save(
                    owner_id=owner_id,
                    kind="image",
                    filename=("image.png" if generated.mime_type == "image/png"
                              else "image.jpg"),
                    mime_type=generated.mime_type,
                    data=generated.data,
                    source="image_gen",
                )
            except MediaError as exc:
                logger.info("app image not stored: %s", type(exc).__name__)
                return None
            media_id = str(record["id"])
            body = spec.caption_ar
            if image_gen.HONEST_LIMITS_AR:
                body = f"{body}\n{image_gen.HONEST_LIMITS_AR}".strip()

        note = {"kind": "image", "media_id": media_id} if media_id else {"kind": "image_refused"}
        await self.session.execute(text(
            "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
            "VALUES (:c, :o, 'inbound', :body, 'approved')"
        ), {"c": conversation_id, "o": owner_id, "body": inbound_text})
        result = await self.session.execute(text(
            "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status, delivery_note) "
            "VALUES (:c, :o, 'outbound', :body, 'approved', CAST(:note AS jsonb)) RETURNING id"
        ), {"c": conversation_id, "o": owner_id, "body": body,
            "note": json.dumps(note, ensure_ascii=False)})
        await self.session.execute(text(
            "UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :c AND owner_id = :o"
        ), {"c": conversation_id, "o": owner_id})
        await self.session.commit()
        return {"status": "image_answer", "message_id": str(result.scalar_one()),
                "reply": body, "media_id": media_id}

    async def _app_build_answer_in_app(
        self,
        *,
        owner_id: UUID,
        conversation_id: UUID,
        inbound_text: str,
    ) -> dict[str, Any] | None:
        """تطبيق صغير كملف HTML واحد في المحادثة، أو None لو مش طلب بناء.

        قرار الوالد ١٩ ديسمبر ٢٠٢٦: المرحلة الأولى ملف واحد مكتفي بذاته
        يتفتح على الموبايل من غير نت. الملف بيتحفظ في مخزن الوسائط، والرسالة
        بتشيل `delivery_note` فيه معرّفه عشان الواجهة تعرضه.
        """
        from app.brain import app_builder
        from app.media import MediaError, MediaStore

        if not app_builder.looks_like_build_request(inbound_text):
            return None
        try:
            # نفس سلسلة المزوّدين اللي بترد على أي سؤال (مع الحصص والتراجع)،
            # مش مفتاح محفوظ ممكن مايكونش موجود.
            async def _ask_for_file(messages):
                # ملف واحد كامل محتاج توكنز أكتر من رد عادي.
                return await self._complete(
                    messages, question=inbound_text, max_tokens=6000,
                    # ميزانية أطول للتيرن ده: كتابة ملف كامل مش رد قصير.
                    budget_seconds=150.0,
                )

            html = await app_builder.build(_ask_for_file, inbound_text)
        except app_builder.BuildRefused as exc:
            # ملف بيحتاج نت مش تطبيق في إيده: بنقول السبب بدل ما نبعت حاجة
            # بتقف أول ما الشبكة تقطع.
            body = f"مقدرتش أجهّز ملف يشتغل من غير نت: {exc.reason_ar}"
            media_id = None
        except Exception as exc:  # noqa: BLE001 — البناء مايوقفش الرد
            logger.info("app build falls back to text: %s", type(exc).__name__)
            return None
        else:
            try:
                record = await MediaStore(
                    self.session, data_dir=self.settings.data_dir
                ).save(
                    owner_id=owner_id,
                    kind="document",
                    filename="app.html",
                    mime_type="text/html",
                    data=html.encode("utf-8"),
                    source="app_builder",
                )
            except MediaError as exc:
                logger.info("app build not stored: %s", type(exc).__name__)
                return None
            media_id = str(record["id"])
            body = ("ده التطبيق. نزّل الملف وافتحه من الموبايل — "
                    "بيشتغل من غير نت.")
            # الملف نفسه بيتحفظ الأول: أي خطوة بعد كده ممكن تفشل، والملف
            # لازم يفضل موجود.
            await self.session.commit()
            # الملف بيتبعت لأحمد على تيليجرام كمان، كمسودة يوافق عليها.
            # (١٩ ديسمبر ٢٠٢٦ — قرار الوالد: ملف واحد في إيده على تيليجرام.)
            try:
                from app.brain import app_delivery

                draft = await app_delivery.enqueue_built_app(
                    self.session, owner_id=owner_id, record=record, caption=body,
                )
                await self.session.commit()
                # مسودة راجعة لشات صاحبه نفسه مفيش حد يعتمدها غيره.
                # (١٩ ديسمبر ٢٠٢٦ — أحمد مستني الملف على موبايله.)
                if draft is not None:
                    await self._auto_approve_own_chat(
                        draft, recipient_id=draft.get("recipient_id"),
                    )
            except Exception as exc:  # noqa: BLE001 — الإرسال مايوقفش الرد
                # أي خطأ SQL بيسيب المعاملة مقفولة، وكل كتابة بعدها بتفشل
                # بـInFailedSQLTransaction. الـrollback بيرجّعها صالحة.
                # (١٩ ديسمبر ٢٠٢٦ — «حصلت مشكلة عندي» على طلب بناء.)
                # السطر من غير سبب بيسيب الخطأ مخفي زي ما حصل قبل كده.
                logger.info("built app not queued for telegram: %s", exc)
                await self.session.rollback()
        note = ({"kind": "document", "media_id": media_id}
                if media_id else {"kind": "app_build_refused"})
        await self.session.execute(text(
            "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
            "VALUES (:c, :o, 'inbound', :body, 'approved')"
        ), {"c": conversation_id, "o": owner_id, "body": inbound_text})
        result = await self.session.execute(text(
            "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status, delivery_note) "
            "VALUES (:c, :o, 'outbound', :body, 'approved', CAST(:note AS jsonb)) RETURNING id"
        ), {"c": conversation_id, "o": owner_id, "body": body,
            "note": json.dumps(note, ensure_ascii=False)})
        await self.session.execute(text(
            "UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :c AND owner_id = :o"
        ), {"c": conversation_id, "o": owner_id})
        await self.session.commit()
        return {"status": "app_built" if media_id else "app_build_refused",
                "message_id": str(result.scalar_one()),
                "reply": body, "media_id": media_id}

    async def _app_build_for_channel(self, *, owner_id, connector_account_id, recipient_id, provider, inbound_text, provider_message_id) -> dict | None:
        from app.brain import app_builder
        from app.media import MediaError, MediaStore

        # لو الرسالة مش طلب بناء، بنرجع فورًا بدون ما ناكل أي توكنز.
        if not app_builder.looks_like_build_request(inbound_text):
            return None

        # نفس سلسلة المزود اللي بتستخدمها أي إجابة، عشان السلوك يبقى واحد.
        async def _ask_for_file(messages):
            # ملف واحد كامل محتاج توكنز أكتر من رد عادي.
            return await self._complete(
                messages,
                question=inbound_text,
                max_tokens=6000,
                # ميزانية أطول للتيرن ده: كتابة ملف كامل مش رد قصير.
                budget_seconds=150.0,
            )

        try:
            html = await app_builder.build(_ask_for_file, inbound_text)
        except app_builder.BuildRefused as exc:
            # ملف بيحتاج نت مش تطبيق في إيده: بنقول السبب بدل ما نبعت حاجة
            # بتقف أول ما الشبكة تقطع.
            body = f"مقدرتش أجهّز ملف يشتغل من غير نت: {exc.reason_ar}"
            media_id = None
        except Exception as exc:
            # noqa: BLE001 — البناء مايوقفش الرد
            logger.info("app build falls back to text: %s", type(exc).__name__)
            return None
        else:
            try:
                record = await MediaStore(
                    self.session,
                    data_dir=self.settings.data_dir,
                ).save(
                    owner_id=owner_id,
                    kind="document",
                    filename="app.html",
                    mime_type="text/html",
                    data=html.encode("utf-8"),
                    source="app_builder",
                )
            except MediaError as exc:
                logger.info("app build not stored: %s", type(exc).__name__)
                return None

            media_id = str(record["id"])
            body = (
                "ده التطبيق. نزّل الملف وافتحه من الموبايل — "
                "بيشتغل من غير نت."
            )

            # الملف نفسه بيتحفظ الأول: أي خطوة بعد كده ممكن تفشل، والملف
            # لازم يفضل موجود.
            await self.session.commit()

            # الملف بيتبعت على تيليجرام كمان، كمسودة يوافق عليها.
            # (١٩ ديسمبر ٢٠٢٦ — قرار الوالد: ملف واحد في إيده على تيليجرام.)
            queued = False
            try:
                from app.brain import app_delivery
                built_draft = await app_delivery.enqueue_built_app(
                    self.session,
                    owner_id=owner_id,
                    record=record,
                    caption=body,
                )
                await self.session.commit()
                # المسودة دي مستند تاني، منفصل عن رد النص؛ تركها غير موافق
                # هو سبب بقاء الملف في الـoutbox عند ٠٦:٠٧ بتاريخ ١٩ ديسمبر ٢٠٢٦.
                if built_draft:
                    queued = True
                    await self._auto_approve_own_chat(built_draft, recipient_id=recipient_id)
            except Exception as exc:
                # noqa: BLE001 — الإرسال مايوقفش الرد
                # أي خطأ SQL بيسيب المعاملة مقفولة، وكل كتابة بعدها بتفشل
                # بـInFailedSQLTransaction. الـrollback بيرجّعها صالحة.
                # (١٩ ديسمبر ٢٠٢٦ — «حصلت مشكلة عندي» على طلب بناء.)
                logger.info("built app not queued for telegram: %s", exc)
                await self.session.rollback()
            if not queued:
                body = body + " " + "الملف اتحفظ بس مش قادر أبعتلك عليه على تيليجرام دلوقتي، فمفيش ملف مرفق جاي."

        # الرد بيتحفظ كمسودة في القناة، بمفتاح واحد لكل رسالة وصلت.
        draft = await self._create_draft(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=body,
            idempotency_key=f"app-build:{provider_message_id}",
        )
        # مسودة راجعة لشات صاحبه نفسه مفيش حد يعتمدها غيره، وكانت هتقعد في
        # الأوت بوكس للأبد — نفس اللي بيتعمل مع مسودة الصورة.
        # (١٩ ديسمبر ٢٠٢٦ — أحمد مستني الملف على موبايله.)
        await self._auto_approve_own_chat(draft, recipient_id=recipient_id)

        return {
            "status": "app_built" if media_id else "app_build_refused",
            "reply": body,
            "media_id": media_id,
            "draft": draft,
        }

    def _recall_guard(
        self,
        *,
        question: str | None,
        inbound_text: str,
        memories: list[dict] | tuple,
        history: list[dict] | tuple | None,
    ) -> str | None:
        """The honest line when a recall question has nothing behind it.

        A question about what he said before is answered from his memories and
        the turns before it. When neither holds anything, the model has been
        seen inventing a memory and attributing it to him, which borrows a
        trust it has not earned. This returns the honest line instead.
        (١٨ ديسمبر ٢٠٢٦)
        """
        # سؤال عن نفسه («مدرستي ايه؟») زي سؤال الاسترجاع: لو مفيش ذكرى،
        # الرد الصح إنه يقول مفيش، مش «دورت وملقيتش مصدر» — ده سؤال عن
        # صاحبه مش حقيقة على النت. (١٨ ديسمبر ٢٠٢٦)
        text = question or inbound_text
        if not (_asks_to_recall(text) or _about_him(text)):
            return None
        if memories:
            return None
        for item in history or ():
            text = str(
                (item or {}).get("text")
                or (item or {}).get("content")
                or ""
            ).strip()
            if text and text != str(inbound_text or "").strip():
                return None
        return MEMORY_NOTHING_LINE

    async def _no_refusal_on_ordinary_questions(
        self,
        reply: str,
        *,
        inbound_text: str,
        ask_again,
        turn_id: Any = None,
    ) -> str:
        """A question that needs no source is answered, not refused.

        The no-source line belongs to a claim about the world that must be
        current and could not be found. Asked for a joke, a word's meaning, a
        rule or a formula, that line is not an answer: the model is asked once
        more, plainly, to answer from what it knows. A live-fact question that
        found nothing keeps its honest refusal. (١٨ ديسمبر ٢٠٢٦)
        """
        if not str(reply or "").strip().startswith(grounding.HONEST_UNCERTAIN):
            return reply
        if web_search.needs_search(inbound_text):
            return reply
        try:
            retried = await ask_again()
        except Exception as exc:  # noqa: BLE001 — الرد الأول يفضل زي ما هو
            logger.warning("direct-answer retry failed: %s", type(exc).__name__)
            return reply
        # مش بنسجل model_ms هنا: `_ask` بيسجل مرحلته بنفسه لما ياخد turn_id،
        # وإضافة الاتنين بتخلي الرقم ضعف الحقيقة. (١٩ ديسمبر ٢٠٢٦)
        text = str(retried or "").strip()
        if not text or text.startswith(grounding.HONEST_UNCERTAIN):
            return reply
        return retried

    async def answer_in_app(
        self,
        *,
        owner_id: UUID,
        conversation_id: UUID,
        inbound_text: str,
        style: str | None = None,
    ) -> dict[str, Any]:
        """Answer in the app, and record how long the stages took.

        The timing table had no rows for this path at all: every speed number
        for the app was measured from outside, which cannot say which stage
        ate the time. The turn is timed here and flushed whatever happens,
        including a failure, because a slow failure is the case worth
        attributing. (١٨ ديسمبر ٢٠٢٦)
        """
        turn_id = uuid4()
        try:
            return await self._answer_in_app_turn(
                owner_id=owner_id,
                conversation_id=conversation_id,
                inbound_text=inbound_text,
                style=style,
                turn_id=turn_id,
            )
        finally:
            await timing.flush(self.session, turn_id)

    async def _quota_is_gone(self) -> bool:
        """True بس لو كل مزوّد في السلسلة وصل سقفه اليومي فعلًا.

        الفحص نفسه اللي بيستبعاد المزوّدين قبل الطلب هو اللي بيقرر الجملة،
        عشان الجملة تبقى عن الحصة الحقيقية. ولو الفحص نفسه وقع، الإجابة
        False: مانقولش للطالب إن حصته خلصت بسبب خطأ عندنا.
        (١٨ ديسمبر ٢٠٢٦)
        """
        try:
            from app import model_registry, provider_quota

            left = await provider_quota.filter_chain(
                self.session, model_registry.usable())
        except Exception:  # noqa: BLE001 — الفحص وقع مش معناه إن الحصة خلصت
            logger.warning("quota check failed, not claiming the quota is gone")
            return False
        return not left

    async def _answer_in_app_turn(
        self,
        *,
        owner_id: UUID,
        conversation_id: UUID,
        inbound_text: str,
        style: str | None = None,
        turn_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Answer inside an app conversation, and leave the answer as a draft.

        Same rules as every other surface: the reply is stored with status
        'draft', so the owner approves it in the app before it counts. The
        history comes from the app's own thread instead of a channel.
        """
        from app import tool_intent
        from app.brain import reminder_intent, search_answers, writing_intent

        # كل رسالة في شات التطبيق بتتحفظ في الذاكرة زي أي قناة تانية.
        # ١٩ ديسمبر ٢٠٢٦: المسار ده ماكانش بيكتب ذاكرة خالص، فحاجة قالها
        # هنا ولسه سايلها في محادثة تانية كان الرد عليها «مفيش عندي حاجة
        # محفوظة» — وهي محفوظة في ولا مكان. الكتابة رخيصة (سطر واحد، من
        # غير استخراج) وبتتعمل قبل أي رد عشان تتحفظ حتى لو المزوّد واقع.
        await self._remember_turn(
            owner_id=owner_id,
            text_body=inbound_text,
            provider="app",
            recipient_id=conversation_id,
            turn_id=turn_id,
        )

        # طلب بناء تطبيق: ملف HTML واحد في إيده، مش كلام عن تطبيق.
        # (١٩ ديسمبر ٢٠٢٦ — قرار الوالد: المرحلة الأولى ملف واحد.)
        built = await self._app_build_answer_in_app(
            owner_id=owner_id,
            conversation_id=conversation_id,
            inbound_text=inbound_text,
        )
        if built is not None:
            return built

        # حساب بسيط: بيتحسب بالكود، مش بالموديل ومش بالبحث.
        # (١٨ ديسمبر ٢٠٢٦)
        from app import arithmetic as arithmetic_module

        arithmetic_line = arithmetic_module.solve(inbound_text)
        if arithmetic_line is not None:
            await self.session.execute(text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
                "VALUES (:c, :o, 'inbound', :body, 'approved')"
            ), {"c": conversation_id, "o": owner_id, "body": inbound_text})
            stored = await self.session.execute(text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
                "VALUES (:c, :o, 'outbound', :body, 'approved') RETURNING id"
            ), {"c": conversation_id, "o": owner_id, "body": arithmetic_line})
            await self.session.execute(text(
                "UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :c AND owner_id = :o"
            ), {"c": conversation_id, "o": owner_id})
            await self.session.commit()
            return {"status": "arithmetic_answer",
                    "message_id": str(stored.scalar_one()),
                    "reply": arithmetic_line}

        # «ارسملي …» في شات التطبيق: طلب رسم، مش سؤال بيتدور له على مصدر.
        # (١٨ ديسمبر ٢٠٢٦ — قياس حي: الطلب كان بيروح للبحث ويرجع «ملقيتش
        # مصدر واضح»، مع إن مسار الرسم موجود وشغّال على قنوات تانية.)
        drawn = await self._image_answer_in_app(
            owner_id=owner_id,
            conversation_id=conversation_id,
            inbound_text=inbound_text,
        )
        if drawn is not None:
            return drawn

        receipt = await reminder_intent.handle(
            self.session, owner_id, inbound_text,
            app_conversation_id=conversation_id, commit=False,
        )
        draft = writing_intent.grounded_correspondence(inbound_text) if receipt is None else None
        search = None
        if receipt is None and draft is None:
            search_started = timing.now_ms()
            search = await search_answers.in_app(inbound_text, tool_intent.detect(inbound_text))
            if turn_id is not None:
                timing.add(turn_id, "search_ms", timing.now_ms() - search_started)
        if receipt is not None or draft is not None or search is not None:
            immediate = receipt or draft or search.text
            await self.session.execute(text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status) "
                "VALUES (:c, :o, 'inbound', :body, 'approved')"
            ), {"c": conversation_id, "o": owner_id, "body": inbound_text})
            result = await self.session.execute(text(
                "INSERT INTO kemet_app_messages (conversation_id, owner_id, direction, body, status, delivery_note) "
                "VALUES (:c, :o, 'outbound', :body, :message_status, "
                "CASE WHEN :is_search THEN jsonb_build_object('kind', 'search_answer') END) RETURNING id"
            ), {"c": conversation_id, "o": owner_id, "body": immediate, "is_search": search is not None,
                "message_status": "draft" if draft is not None else "approved"})
            await self.session.execute(text(
                "UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :c AND owner_id = :o"
            ), {"c": conversation_id, "o": owner_id})
            await self.session.commit()
            status = "drafted" if draft is not None else "search_answer" if search is not None else "reminder_receipt"
            return {"status": status, "message_id": str(result.scalar_one()), "reply": immediate}

        if not self.enabled:
            return {"status": "disabled"}

        rows = await self.session.execute(
            text(
                "SELECT direction, body FROM kemet_app_messages "
                "WHERE conversation_id = :c ORDER BY created_at"
            ),
            {"c": conversation_id},
        )
        history = [
            {"direction": row[0], "text": row[1]} for row in rows.all()
        ]

        await self.session.execute(
            text(
                "INSERT INTO kemet_app_messages "
                "(conversation_id, owner_id, direction, body, status) "
                "VALUES (:c, :o, 'inbound', :b, 'approved')"
            ),
            {"c": conversation_id, "o": owner_id, "b": inbound_text},
        )

        try:
            reply = await self._ask(
                owner_id=owner_id,
                connector_account_id=conversation_id,
                recipient_id=conversation_id,
                provider="app",
                inbound_text=inbound_text,
                history=history,
                style=style,
                # المعرّف بيدخل جوه `_ask` عشان البحث الحقيقي (اللي بيحصل
                # جوه مرحلة الرد) يتقاس لوحده في search_ms. قبل كده كان
                # search_ms بيقيس المسار السريع بس (١.٢ مللي) والبحث
                # بيتحسب على الموديل. (١٩ ديسمبر ٢٠٢٦)
                turn_id=turn_id,
            )
            # سؤال مش محتاج بحث، والرد طلع سطر «دورت وملقيتش مصدر»: السطر
            # ده مش رد على نكتة أو معنى كلمة أو شرح قاعدة، فبنطلب من الموديل
            # مرة واحدة يجاوب مباشرة. (١٨ ديسمبر ٢٠٢٦ — حملة الأسئلة: «who و
            # whom» كان لسه بيرفض بعد ما القاعدة دخلت البرومبت.)
            reply = await self._no_refusal_on_ordinary_questions(
                reply,
                inbound_text=inbound_text,
                ask_again=lambda: self._ask(
                    owner_id=owner_id,
                    connector_account_id=conversation_id,
                    recipient_id=conversation_id,
                    provider="app",
                    turn_id=turn_id,
                    inbound_text=inbound_text,
                    history=history,
                    style=style,
                    instruction=DIRECT_ANSWER_INSTRUCTION,
                ),
                turn_id=turn_id,
            )
        except BrainNotConfigured:
            await self.session.commit()
            return {"status": "disabled"}
        except BrainError as exc:
            # السلسلة خلصت ومفيش مزوّد رد. اللي بيشوفه الطالب بيتقرر من
            # الحصة الفعلية، مش من نص الخطأ: مزوّد واحد بيرد 429 كان بيخلّي
            # الرد كله «خلصت الحصة» والباقي لسه عنده حصة.
            # (١٨ ديسمبر ٢٠٢٦ — قياس حي ٢٣:٥٥: السلسلة فيها مزوّد شغال
            # بيرد في ٢.٥ ثانية، والطالب قرا «خلصت الحصة».)
            await self.session.commit()
            # الاسم `message` مش `text`: الدالة بتستخدم text() بتاعة SQLAlchemy،
            # وأي متغير محلي بنفس الاسم بيخلي كل استعلام قبلها يقع
            # (UnboundLocalError). (١٨ ديسمبر ٢٠٢٦)
            _note_app_failure(exc)
            if await self._quota_is_gone():
                return {
                    "status": "failed",
                    "detail": "rate_limited",
                    "reply": QUOTA_GONE_LINE,
                }
            logger.exception("app conversation reply failed: %s", type(exc).__name__)
            return {
                "status": "failed",
                "detail": type(exc).__name__,
                "reply": APP_TROUBLE_LINE,
            }
        except Exception as exc:
            await self.session.commit()
            # اسم الاستثناء الإنجليزي مش رد: الطالب شاف «ProviderNotConfigured»
            # وسط كلام عربي. الرد بقى عربي وصادق، والسبب الحقيقي في اللوج.
            # (١٨ ديسمبر ٢٠٢٦ — حملة الأسئلة: ٣ حالات من ٢٢٩.)
            logger.exception("app conversation reply failed: %s", type(exc).__name__)
            # آخر فشل، بأسماء الملفات والسطور، عشان يتقري من /health بدل ما
            # نفتح لوج Railway في متصفح كل مرة. (١٨ ديسمبر ٢٠٢٦)
            _note_app_failure(exc)
            return {
                "status": "failed",
                "detail": type(exc).__name__,
                "reply": APP_TROUBLE_LINE,
            }

        stored = await self.session.execute(
            text(
                "INSERT INTO kemet_app_messages "
                "(conversation_id, owner_id, direction, body, status) "
                "VALUES (:c, :o, 'outbound', :b, 'draft') "
                "RETURNING id, status"
            ),
            {"c": conversation_id, "o": owner_id, "b": reply},
        )
        draft = stored.mappings().one()
        await self.session.execute(
            text("UPDATE kemet_app_conversations SET updated_at = now() WHERE id = :c"),
            {"c": conversation_id},
        )
        await self.session.commit()
        return {
            "status": "drafted",
            "message_id": str(draft["id"]),
            "message_status": draft["status"],
            "reply": reply,
        }

    async def _voice_draft(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        text_body: str,
        idempotency_key: str,
    ) -> dict[str, Any] | None:
        """The same reply, spoken, as a draft carrying a voice note.

        Only Telegram gets a voice reply. Anything that goes wrong here -
        no speech engine, a blocked service, a file the media store will not
        take - returns None so the caller sends the text instead. Speech is
        never allowed to be the reason a reply does not arrive.
        """
        if provider != "telegram":
            return None
        try:
            audio, mime_type = await tts.synthesize(text_body)
            kind = "voice" if mime_type == "audio/ogg" else "audio"
            extension = ".ogg" if kind == "voice" else ".mp3"
            record = await MediaStore(
                self.session, data_dir=self.settings.data_dir
            ).save(
                owner_id=owner_id,
                kind=kind,
                filename=f"reply{extension}",
                mime_type=mime_type,
                data=audio,
                source="tts",
            )
            created = await OutboxRepository(self.session).create_draft(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                message_kind=kind,
                payload=media_payload(record, None),
                idempotency_key=idempotency_key,
            )
            await self.session.commit()
        except (tts.TTSUnavailable, MediaError, OutboxConflict, OutboxError) as exc:
            logger.info("voice reply falls back to text: %s", redact.scrub(exc))
            await self.session.rollback()
            return None
        except Exception as exc:  # speech must never break a reply
            logger.warning("voice reply skipped: %s", type(exc).__name__)
            await self.session.rollback()
            return None

        outbox_id = created["id"] if isinstance(created, dict) else created.id
        digest = (
            created["payload_digest"]
            if isinstance(created, dict)
            else getattr(created, "payload_digest", None)
        )
        return {"outbox_id": str(outbox_id), "payload_digest": digest}

    async def _image_draft(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        text_body: str,
        idempotency_key: str,
    ) -> dict[str, Any] | None:
        """A made image, as a draft that carries the picture and a caption.

        Same rule as speech: an image that cannot be made is never the
        reason a message goes unanswered. Every failure returns None and the
        normal text reply happens instead.
        """
        try:
            try:
                client = self.client()
            except BrainNotConfigured:
                client = None
            try:
                generated, spec = await image_gen.generate_for_text(
                    text_body, client=client, settings=self.settings
                )
            except image_gen.ImageRefused as exc:
                # A request KEMET will not draw still deserves an answer,
                # in words, saying why rather than going quiet.
                refusal = await self._create_draft(
                    owner_id=owner_id,
                    connector_account_id=connector_account_id,
                    recipient_id=recipient_id,
                    provider=provider,
                    text_body=exc.reason_ar,
                    idempotency_key=f"{idempotency_key}:refused",
                )
                if refusal.get("status") == "failed":
                    return None
                return refusal
            extension = ".png" if generated.mime_type == "image/png" else ".jpg"
            record = await MediaStore(
                self.session, data_dir=self.settings.data_dir
            ).save(
                owner_id=owner_id,
                kind="image",
                filename=f"image{extension}",
                mime_type=generated.mime_type,
                data=generated.data,
                source="image_gen",
            )
            created = await OutboxRepository(self.session).create_draft(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                message_kind="image",
                payload=media_payload(record, spec.caption_ar),
                idempotency_key=idempotency_key,
            )
            await self.session.commit()
        except (
            image_gen.ImageUnavailable,
            MediaError,
            OutboxConflict,
            OutboxError,
        ) as exc:
            logger.info("image reply falls back to text: %s", redact.scrub(exc))
            await self.session.rollback()
            return None
        except Exception as exc:  # an image must never break a reply
            logger.warning("image reply skipped: %s", type(exc).__name__)
            await self.session.rollback()
            return None

        outbox_id = created["id"] if isinstance(created, dict) else created.id
        digest = (
            created["payload_digest"]
            if isinstance(created, dict)
            else getattr(created, "payload_digest", None)
        )
        return {"outbox_id": str(outbox_id), "payload_digest": digest}

    async def _auto_approve_own_chat(
        self,
        draft: dict[str, Any],
        *,
        recipient_id: Any,
    ) -> None:
        """Approve a reply that goes back into the owner's own Telegram chat.

        A draft sent to the owner himself has nobody else to approve it, so
        it would sit in the outbox forever. This approves exactly that one
        case - provider telegram and the recipient equals the chat id
        configured in KEMET_AUTO_REPLY_CHAT_ID. Every other recipient still
        waits for a human approval.
        """
        own_chat = str(
            getattr(self.settings, "auto_reply_chat_id", "") or ""
        ).strip()
        own_whatsapp = _digits(
            str(getattr(self.settings, "auto_reply_whatsapp_number", "") or "")
        )
        outbox_id = draft.get("outbox_id") or draft.get("id")
        if not outbox_id or not (own_chat or own_whatsapp):
            return
        try:
            row = (
                await self.session.execute(
                    text(
                        "SELECT provider, provider_recipient_id "
                        "FROM public.kemet_trusted_recipients "
                        "WHERE id = :r AND revoked_at IS NULL"
                    ),
                    {"r": recipient_id},
                )
            ).first()
            if row is None:
                return
            provider_value = str(row[0]).strip().lower()
            target = str(row[1]).strip()
            if provider_value == "telegram":
                if not own_chat or target != own_chat:
                    return
            elif provider_value == "whatsapp":
                if not own_whatsapp or _digits(target) != own_whatsapp:
                    return
            else:
                return
            await self.session.execute(
                text(
                    "UPDATE public.kemet_connector_outbox "
                    "SET status = 'approved', "
                    "    approval_hash = payload_digest, "
                    "    approved_at = now(), "
                    "    updated_at = now() "
                    "WHERE id = :id AND status = 'draft' "
                    "  AND delivery_outcome = 'pending'"
                ),
                {"id": outbox_id},
            )
            await self.session.commit()
            logger.info("auto-approved reply to the owner's own chat")
        except Exception as exc:  # never break drafting over this
            await self.session.rollback()
            logger.warning("auto-approve skipped: %s", type(exc).__name__)

    async def draft_for_conversation(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: UUID,
        provider: str,
        instruction: str | None = None,
    ) -> dict[str, Any]:
        """
        Draft a reply on demand from the app, using the newest inbound
        message in the conversation as the thing being answered.
        """
        await self._apply_owner_config(owner_id)

        if not self.enabled:
            return {"status": "disabled"}

        history = await self._history(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
        )

        inbound = [
            turn for turn in history if turn["direction"] == "inbound"
        ]
        if not inbound:
            return {"status": "skipped", "reason": "no_inbound"}

        last_inbound = inbound[-1]["text"]

        # نفس قياس الكاش اللي في مسار القناة: المسار ده (مسودة من التطبيق)
        # كان برضه بره القياس، فأي رقم تكرار كان بيطلع ناقص من غير ما يبان.
        # (١٩ ديسمبر ٢٠٢٦ — قرار الوالد: راجع كل مقياس، بيتسجل من كل المسارات؟)
        if last_inbound.strip():
            try:
                from app.db import SessionFactory
                from app.brain import answer_cache as _answer_cache
                from app.brain import rag_chat as _rag_subject

                async with SessionFactory() as _cache_session:
                    await _answer_cache.log_lookup(
                        _cache_session,
                        owner_id,
                        last_inbound,
                        subject=_rag_subject.subject_of(last_inbound),
                    )
            except Exception:  # noqa: BLE001
                # قياس مايكسرش رد
                pass

        turn_id = str(uuid4())
        # المسار ده (مسودة من التطبيق) مكانش بيسجّل أي توقيت، فمسودات التطبيق كانت غير مقاسة بينما تيرنات القنوات مقاسة (١٩ ديسمبر ٢٠٢٦)
        try:
            model_started = timing.now_ms()
            reply = await self._ask(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                inbound_text=last_inbound,
                instruction=instruction,
            )
            model_ms = timing.now_ms() - model_started
        except BrainNotConfigured:
            return {"status": "disabled"}
        except BrainError as exc:
            logger.warning("brain draft failed: %s", redact.scrub(exc))
            return {"status": "failed", "error": str(exc)}
        try:
            await timing.record(self.session, "model_ms", model_ms, turn_id=turn_id)
        except Exception:  # noqa: BLE001
            # قياس مايكسرش رد
            pass

        reply = reply.strip()
        if not reply or reply.startswith(NO_REPLY_MARKER):
            return {"status": "skipped", "reason": "no_reply"}

        draft = await self._create_draft(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=reply[:MAX_REPLY_CHARACTERS],
            idempotency_key=f"brain-manual:{uuid4().hex}",
        )

        if draft.get("status") == "failed":
            return draft

        return {"status": "drafted", "reply": reply, **draft}

    # -----------------------------------------------------------------
    # Internals
    # -----------------------------------------------------------------

    async def _ask(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        inbound_text: str,
        instruction: str | None = None,
        provider: str = "whatsapp",
        prepared: dict[str, Any] | None = None,
        turn_id: str | None = None,
        history: list[dict[str, str]] | None = None,
        style: str | None = None,
    ) -> str:
        # حقيقة ثابتة من الجدول: إجابة حتمية بلا موديل وبلا مصدر وبلا وسم،
        # فمفيش تناقض بين ردّين لنفس السؤال. (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦.)
        fixed = stable_facts.lookup(inbound_text)
        if fixed:
            return fixed

        db_started = timing.now_ms()
        if history is None:
            history = await self._history(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
            )
        # He writes in follow-ups, so the subject of «وكام للعائلة؟» is in the
        # turn before it. The resolver decides which question is searched and
        # which subject the gate is told about; what an answer may say is
        # still the figure rules and the source rule below.
        follow = followup.resolve(inbound_text, history)
        question = follow.question
        memories = await MemoryRepository(self.session).search(
            owner_id=owner_id,
            query=question,
            limit=self._memory_items,
        )
        # A statement he has since corrected must not come back and argue
        # with him in the same prompt.
        memories = memory_rules.reconcile(memories)
        owner_name = await self._owner_name(owner_id)
        timing.add(turn_id, "db_ms", timing.now_ms() - db_started)
        recalled = self._recall_guard(
            question=question,
            inbound_text=inbound_text,
            memories=memories,
            history=history,
        )
        if recalled is not None:
            return recalled

        # A factual question is grounded in a real search. For a price or a
        # time only a sentence that answers *this* question counts as a
        # source, so a US price cannot answer an Egypt question.
        asked = web_search.looks_like_question(question)
        # حساب بسيط مش سؤال رقم محتاج مصدر: الموديل بيحسبه.
        # (١٨ ديسمبر ٢٠٢٦)
        number_question = (
            asked and web_search.wants_numbers(question)
            and not web_search.is_arithmetic(question)
        )

        if prepared is not None:
            search = dict(prepared)
        elif not asked:
            # A statement is not a question: searching for it costs a round
            # trip and returns nothing the reply can use.
            search = {"status": "skipped", "results": [], "accepted": [], "cursor": None}
        elif not web_search.needs_search(question):
            # Advice and a definition are answered from general knowledge, so
            # the search would spend a round trip on pages that cannot answer
            # them. The reply still carries the general-knowledge label.
            search = {"status": "skipped", "results": [], "accepted": [], "cursor": None}
        else:
            search_started = timing.now_ms()
            search = await self._search_for(
                question, number_question=number_question
            )
            timing.add(turn_id, "search_ms", timing.now_ms() - search_started)
            # Keep the pages this search returned, so a change to the ranking
            # can be judged against what really came back instead of pages
            # someone invented. A record that fails is a log line, never a
            # missing answer.
            try:
                await search_candidates.record(
                    self.session,
                    owner_id=owner_id,
                    question=question,
                    results=search.get("results") or [],
                    accepted=search.get("accepted") or [],
                    provider=",".join(search.get("providers") or []),
                )
            except Exception as exc:  # a record must never cost an answer
                logger.info(
                    "search candidates not recorded: %s", type(exc).__name__
                )
            if search.get("status") == "running" and number_question:
                # The search is still going and the reply cannot wait. Promise
                # to come back only if a worker will actually do it; otherwise
                # promise nothing and answer honestly now.
                from app.search_followup import worker_available

                if provider in ("telegram", "whatsapp") and await worker_available(
                    self.session, self.settings
                ):
                    await self._queue_search_followup(
                        owner_id=owner_id,
                        connector_account_id=connector_account_id,
                        recipient_id=recipient_id,
                        provider=provider,
                        question=question,
                        cursor=search.get("cursor"),
                    )
                    return web_search.STILL_SEARCHING
                logger.info("no worker for a follow-up: honest line now")
                return grounding.HONEST_UNCERTAIN

        results: list[dict[str, str]] = list(search.get("results") or [])
        accepted: list[sourcing.AnswerSource] = list(search.get("accepted") or [])

        # Two products in one question is two questions, and the sides are
        # read structurally: a joined name the alias table has never heard of
        # is still a side he asked about, so a gap in the table cannot become
        # a silent one-sided answer. Identity is compared against the span's
        # page_product, never by looking for the name inside a sentence.
        asked_text = question or inbound_text
        sides: list[str] = list(claim_ledger.products_asked(asked_text))
        two_sided = len(sides) >= 2 and not follow.asks_back
        unsourced: list[str] = []
        if two_sided and accepted:
            covered: set[str] = set()
            for span in accepted:
                covered |= claim_ledger.identity_of(
                    getattr(span, "page_product", "") or ""
                )
                covered |= claim_ledger.identity_of(
                    getattr(span, "sentence", "") or ""
                )
            unsourced = [
                side
                for side in sides
                if not (claim_ledger.identity_of(side) & covered)
            ]
        if (
            two_sided
            and accepted
            and not unsourced
            # Two periods named: no path may answer before the period is
            # settled, and the composer would answer the month for both.
            and len(followup.periods_named(question or inbound_text)) < 2
        ):
            # Both sides are sourced, so the only question left is whether
            # they are priced over the same span. Nothing here writes a claim
            # to the ledger: a comparison has no single figure and no single
            # subject, so it is computed at reply time and never persisted.
            composed = _two_sided_answer(sides, accepted)
            if composed:
                return composed

        # Train times have no live source behind this service, so they are
        # answered from the times the search actually printed, with the date
        # stated, or not at all.
        if timetable.looks_like_train_time_question(inbound_text):
            answer = timetable.build_answer(results, today=_cairo_today())
            if answer:
                return answer

        # A factual question with nothing usable is exactly where the model
        # invents a price, so say so in the prompt and then check the answer
        # against what it was actually given. This applies whenever the
        # search produced nothing, including the turns that skipped it: a
        # model told nothing about sources answers as if it had them.
        effective_instruction = instruction
        if (
            not results
            and not instruction
            and (number_question or web_search.needs_search(question))
        ):
            # سؤال مالوش لازمة بحث (رأي، خطة، حساب) مايتقالهوش «مفيش نتايج
            # بحث» — الكلام ده كان بيخلي الموديل يرد بالاعتذار.
            # (١٨ ديسمبر ٢٠٢٦)
            effective_instruction = grounding.NO_SEARCH_INSTRUCTION

        # A question naming two products is two questions, and the search may
        # القناة (تيليجرام/واتساب) مكانتش بتقص بلوك نتايج البحث أبدًا، بينما
        # مسار شات التطبيق كان بيقص البرومبت كله — فمجموعة نتايج كبيرة كانت
        # بتدخل كاملة. (١٩ ديسمبر ٢٠٢٦)
        search_block = web_search.format_for_prompt(results)
        search_block = prompt_budget.cap(
            search_block, prompt_budget.MAX_SEARCH_BLOCK_TOKENS
        )
        if number_question and results:
            search_block += "\n\n" + _number_sources_block(accepted)

        # Companion mood: one line of tone for the prompt, empty while the
        # switch is off. A read that fails returns "" and changes nothing.
        companion_person = companion.person_key_for(provider, str(recipient_id))
        state_block = await companion.state_block(
            self.session, person_key=companion_person, settings=self.settings
        )

        # المهارات الشغالة بس، والفلترة قبل ما الوكيل يشوفها؛ فاضي = البرومبت زي ما هو.
        skills_block = skills.prompt_block_cached(bridges=sorted(tool_executor.TOOLS))

        # ملخصات الجلسات اللي فاتت: بتتكتب كل ليلة من الـdream ومحدش كان
        # بيقراها، فالجلسة الجديدة كانت بتبدأ من غير سياق. فاضي = البرومبت
        # زي ما هو بالحرف. (١٩ ديسمبر ٢٠٢٦)
        sessions_block = await assistant_memory.recent_session_lines(
            self.session, owner_id=owner_id
        )

        messages: Sequence[ChatMessage] = build_messages(
            inbound_text=inbound_text,
            memories=memories,
            history=history,
            owner_name=owner_name,
            instruction=effective_instruction,
            search_results=search_block,
            state_block=state_block,
            style=style,
            skills_block=skills_block,
            sessions_block=sessions_block,
            # القناة اللي بيكلم منها فعلًا: البرومبت كان بيقول «تيليجرام»
            # لأحمد وهو بيكلم في شات التطبيق. (١٩ ديسمبر ٢٠٢٦)
            channel=provider,
        )

        model_started = timing.now_ms()
        reply = await self._complete(messages, question=question)
        timing.add(turn_id, "model_ms", timing.now_ms() - model_started)

        # سؤال عربي ورد إنجليزي خالص («عاصمة كندا ايه؟» -> «Ottawa»): محاولة
        # إصلاح واحدة بتعليمة عربية صريحة، ولو لسه إنجليزي بنقولها بالعربي
        # بصراحة بدل ما نبعت كلمة إنجليزي لوحدها. (١٩ ديسمبر ٢٠٢٦)
        # تعليق «من معرفتي العامة» بيتشال هنا كمان، عشان مسار شات التطبيق
        # مابيعدّيش على _create_draft. (١٩ ديسمبر ٢٠٢٦.)
        reply = reply_hygiene.strip_grounding_tail(reply)

        # إعراب متناقض مايوصلش للطالب: الحارس بيشوف شكل الكلمة في الجملة
        # والرد بيقول إيه، ولو فيه تناقض بيرجّع سطر رفض صريح.
        # (١٩ ديسمبر ٢٠٢٦ — ٥ من ١٠ جمل إعراب طلعت غلط بثقة.)
        # LaTeX خام وشرح مكرر مرتين مايوصلوش للطالب.
        # (١٩ ديسمبر ٢٠٢٦ — رد الكيمياء كان الشرح والنتيجة مكررين حرفيًا.)
        reply = latex_scrub.polish(reply)

        _irab_refusal = irab_guard.check(inbound_text, reply)
        if _irab_refusal:
            logger.info("irab answer refused: contradicts the sentence")
            reply = _irab_refusal

        if language_guard.should_repair(inbound_text, reply):
            repair_started = timing.now_ms()
            try:
                reply = await self._complete(
                    list(messages) + [
                        ChatMessage(role="user",
                                    content=language_guard.REPAIR_INSTRUCTION)
                    ],
                    question=question,
                )
            except BrainError:
                reply = ""
            timing.add(turn_id, "model_ms", timing.now_ms() - repair_started)
            if not reply.strip() or language_guard.is_latin_only(reply):
                reply = language_guard.ARABIC_FALLBACK

        # Code carries numeric literals that are not claims about the world,
        # so the number guard would eat a program line by line.
        if _looks_like_code_request(inbound_text):
            return reply

        # The answering clause is settled before anything is recorded. A
        # price the question did not ask about is trimmed here rather than
        # after the ledger is written, so the ledger holds the text he
        # actually sees and never a claim that was cut before delivery.
        if number_question:
            reply = sourcing.answer_clause(reply, question)

        # What the model asserted is recorded against the evidence it was
        # actually given, and a checkable assertion that nothing carries does
        # not survive to the gate. This runs on the model's own words, before
        # the app composes its honest framing: a line the app writes itself is
        # not a claim to be judged.
        # Every sentence the ledger may weigh is tagged with its class. The
        # search snippets are deliberately absent: a snippet the gate refused
        # is not evidence, and raw results are the gate's business. Our own
        # earlier replies are tagged so the ledger can refuse them; a span an
        # earlier turn actually earned comes back separately, as a source.
        evidence = self._evidence_for(
            inbound_text=inbound_text,
            owner_name=owner_name,
            memories=memories,
            history=history,
        )
        evidence.extend(
            await claim_ledger.recent_spans(self.session, owner_id=owner_id)
        )
        # A tax question is refused before the ledger sees it: the ledger
        # holds no tax flag, so every sentence carrying a figure would be
        # weighed against evidence that cannot settle what was asked.
        tax_asked = claim_ledger.asks_about_tax(question)
        if tax_asked:
            reply = grounding.TAX_SILENT
        before_ledger = reply
        if web_search.is_arithmetic(question):
            # ٢٥٠٠ ناقص ٣٧٪ رقم محسوب مش مرويّ عن مصدر، فمايتوزنش في
            # دفتر الأدلة. (١٨ ديسمبر ٢٠٢٦)
            pass
        else:
            reply = await claim_ledger.settle(
                self.session,
                owner_id=owner_id,
                turn_id=turn_id,
                surface=provider,
                reply=reply,
                accepted=accepted,
                question=question,
                evidence=evidence,
                # سؤال مش محتاج بحث (نكتة، معنى كلمة، قاعدة، صيغة، تعريف،
                # نصيحة) بيتقال عليه «ده من معلوماتي العامة» بدل ما يترفض.
                # (١٨ ديسمبر ٢٠٢٦)
                general_ok=not web_search.needs_search(question),
            )
        # The general-knowledge note is a label on an answer, not part of it.
        # It comes off here so every stage below works on the bare answer, and
        # it goes back on once, at the end, only if that answer is untouched.
        reply, general_bare = claim_ledger.detach_general_note(reply)
        # A refusal is the answer, not a draft to rebuild. When every sentence
        # carrying a figure was refused, the composer below must not put that
        # figure back from the sources the ledger has just weighed and turned
        # down - «بكام اشتراك أنغامي للعائلة؟» with only a Shahid sentence in the
        # results was answered with the Shahid figure that way.
        refused_every_figure = tax_asked or bool(
            re.search(r"[0-9\u0660-\u0669]", before_ledger or "")
        ) and (
            not reply.strip()
            or reply.strip().startswith(grounding.HONEST_UNCERTAIN)
        )

        sources: list[str | None] = [inbound_text, question, owner_name]
        # A memory can be his words and still not be today's price: what he
        # said about a figure months ago cannot answer a figure asked now.
        sources.extend(memory_rules.current_figure_sources(memories))
        sources.extend(str(turn.get("text") or "") for turn in history)
        sources.extend(
            f"{item.get('title', '')} {item.get('snippet', '')}" for item in results
        )

        # Relevance, not presence. On a number question the only numbers a
        # reply may state are the ones in a sentence that answers the
        # question: the same product, the same locale, the same period. A
        # number that merely sits in the results is not a source.
        number_sources: list[str | None] = list(sources)
        # Any figure in a reply has to come from a sentence that clears the
        # three-tier rule: the organisation's own site, or two independent
        # sources stating the same thing. One secondary source is not
        # enough for a specific number, whatever it calls itself.
        if number_question or (asked and accepted):
            allowed = sourcing.allowed_sources(question, accepted)
            number_sources = [inbound_text, question, owner_name]
            number_sources.extend(memory_rules.current_figure_sources(memories))
            number_sources.extend(str(turn.get("text") or "") for turn in history)
            number_sources.extend(sourcing.sentences(allowed))

        cleaned, removed = grounding.strip_unsupported(reply, number_sources)
        if removed:
            logger.info("dropped %s ungrounded number(s)", len(removed))
            reply = cleaned or grounding.HONEST_UNCERTAIN

        # Numbers written as words ("خمسين جنيه") are the same claim.
        cleaned, removed_words = grounding.strip_unsupported_word_numbers(
            reply, number_sources
        )
        if removed_words:
            logger.info("dropped %s ungrounded number word(s)", len(removed_words))
            reply = cleaned or grounding.HONEST_UNCERTAIN

        cleaned, invented = off_context.strip_invented_artifacts(reply, sources)
        if invented:
            logger.info("dropped off-context artifact(s): %s", invented)
            reply = cleaned or grounding.HONEST_UNCERTAIN

        cleaned, invented_claims = claims.strip_unsupported_claims(reply, sources)
        if invented_claims:
            logger.info("dropped unsupported claim(s): %s", invented_claims)
            reply = cleaned or grounding.HONEST_UNCERTAIN

        if number_question:
            # The reply may name only the source the accepted sentence came
            # from, and it may not send him off to ask somebody else about a
            # subscription price.
            cleaned, wrong_sources = sourcing.strip_foreign_sources(reply, accepted)
            if wrong_sources:
                logger.info("dropped foreign source(s): %s", wrong_sources)
                reply = cleaned
            cleaned, deflections = sourcing.strip_ask_someone_else(reply)
            if deflections:
                logger.info("dropped deflection(s): %s", len(deflections))
                reply = cleaned

        if number_question:
            reply = _number_reply(
                reply,
                question,
                [] if refused_every_figure else accepted,
                results,
            )
        if (
            accepted
            and reply.strip().startswith(grounding.HONEST_UNCERTAIN)
            and (
                len(sides) > 1
                or sourcing.question_profile(question).intent != "price"
            )
        ):
            # A turn that accepted a source may not say nothing was found: the
            # stall line is a claim about what the search did, and here it did
            # find something. The figure is still refused; the claim is not.
            # A price question with one product keeps the honest line: there
            # the sources were the wrong people to ask, not something found.
            names = " و".join(sides) if sides else ""
            reply = (
                ""
                if refused_every_figure
                else sourcing.number_answer(question, accepted)
            ) or grounding.found_without_figure(names)

        if (
            number_question
            and reply.strip() in (grounding.HONEST_UNCERTAIN,
                                  grounding.FOUND_BUT_NO_FIGURE)
        ):
            # جملة فيها رقمين (سعر عادي وسعر خاص): بنقتبسها زي ما هي مع اسم
            # المتجر واللينك، ومابنختارش رقم ونقدّمه كإنه السعر.
            # (١٨ ديسمبر ٢٠٢٦)
            quoted = (_quote_source_line(accepted, question)
                      if any(_has_two_figures(getattr(src, "sentence", ""))
                             for src in accepted or [])
                      else None)
            if quoted:
                reply = quoted

        if (
            not accepted
            and results
            and number_question
            and reply.strip() == grounding.HONEST_UNCERTAIN
        ):
            # مصادر اتجابت واترفضت: «ملقيتش مصدر واضح» جملة غلط عن اللي حصل،
            # والصادق إننا لقينا صفحات ومقدرناش نأكد منها رقم.
            # (١٨ ديسمبر ٢٠٢٦ — سؤال الدولار رجّع المصري اليوم واتقال مفيش مصدر.)
            # أسماء المواقع بتفضل في التتبّع، مش في وش الطالب.
            # (١٨ ديسمبر ٢٠٢٦)
            reply = grounding.FOUND_BUT_NO_FIGURE

        if (
            not accepted
            and reply.strip().startswith(grounding.HONEST_UNCERTAIN)
            and sourcing.question_profile(question).intent == "count"
            and any(
                sourcing.carries_the_number_type(
                    "count", f"{item.get('title', '')} {item.get('snippet', '')}"
                )
                for item in results
            )
        ):
            # The gate refused a sentence that counts something. The search
            # still found pages with numbers, and the stall line says it did
            # not, so it says what happened instead.
            reply = grounding.found_without_figure()

        if unsourced:
            # Said after the answer, and only for a side with no accepted
            # span: a turn that accepted nothing claims nothing, and a side
            # that has a source is never called unsourced.
            reply = " ".join(
                [reply.strip()] + [grounding.missing_side(name) for name in unsourced]
            ).strip()

        if follow.asks_back and reply.strip().startswith(grounding.HONEST_UNCERTAIN):
            # Nothing in the conversation names what he is asking about, so the
            # stall is not the answer: ask him which service he means.
            # A question naming two periods asks which one rather than
            # answering for one of them and leaving the other unspoken.
            reply = follow.ask or followup.ASK_WHICH_SERVICE

        if len(followup.periods_named(question or "")) > 1:
            # «بكام نتفليكس في الشهر وفي السنة؟» names both periods. A sentence
            # stating one of them answers half the question and picking one
            # silently answers for him, so ask which period he means.
            reply = followup.ASK_WHICH_PERIOD
        # What he said months ago is not today's figure, but it is still what
        # he said. When nothing else could answer the question, say it with its
        # month instead of going silent.
        dated = memory_rules.dated_fallback(
            reply, question or inbound_text, memories
        )
        if dated:
            reply = dated

        # تيرن مافيهوش بحث خالص مابيقولش «دورت وملقيتش مصدر»: الجملة دي
        # ادّعاء عن حاجة ماحصلتش. (١٩ ديسمبر ٢٠٢٦ — «اعملي تطبيق آلة حاسبة»
        # ردّ «دورت وملقيتش مصدر واضح»، والباحث مااتنداش أصلًا.)
        if (
            reply.strip().startswith(grounding.HONEST_UNCERTAIN)
            and not number_question
            and str((search or {}).get("status") or "") == "skipped"
        ):
            reply = grounding.NO_SEARCH_ASK_MORE

        # The reply is cleaned for delivery here, before the label goes on, so
        # that attach_general_note is the last thing to touch the text: a
        # stage after it that changed the ending would turn a good answer
        # into a fragment (see tests: the delivered text equals what attach
        # returned, byte for byte). clean_reply runs again downstream and
        # changes nothing on text that is already clean.
        if not results:
            from app.brain.term_guard import honest_line_for
            _honest = honest_line_for(question or inbound_text)
            if _honest:
                # لا نُجيب عن مصطلح علمي أو نحوي لا تملكه بنك الأسئلة، بل نُقر بذلك بصدق
                return _honest

        return claim_ledger.attach_general_note(
            clean_reply(reply), clean_reply(general_bare) if general_bare else None
        )

    async def _search_for(
        self, inbound_text: str, *, number_question: bool
    ) -> dict[str, Any]:
        """Phase one: a short window inside the reply, then check relevance."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + web_search.FIRST_REPLY_BUDGET_SECONDS

        # A price question reads the publisher's own country page first: that
        # is the page that actually carries his price, and the engines do not
        # return it.
        if number_question:
            official = await self._official_sources(inbound_text, deadline=deadline)
            if official:
                return {
                    "status": "ok",
                    "results": [
                        {"title": "", "url": item.url, "snippet": item.sentence}
                        for item in official
                    ],
                    "accepted": official,
                    "providers": ["official"],
                    "cursor": None,
                }

        try:
            outcome = await web_search.search_outcome(
                inbound_text,
                budget_seconds=web_search.FIRST_REPLY_BUDGET_SECONDS,
                max_attempts=web_search.FIRST_REPLY_ATTEMPTS,
                extended=True,
                relevant=number_question,
            )
        except Exception as exc:  # a search must never block a draft
            logger.info("web search skipped: %s", type(exc).__name__)
            return {"status": "failed", "results": [], "accepted": [], "cursor": None}

        accepted: list[sourcing.AnswerSource] = []
        if outcome.results and number_question:
            accepted = await self._accepted_sources(
                inbound_text, outcome.results, deadline=deadline
            )
        elif outcome.results:
            # Not a price question, but a figure may still appear in the
            # answer: snippets only, so the common case costs no page fetch.
            accepted = self._snippet_sources(inbound_text, outcome.results)
        return {
            "status": outcome.status,
            "results": outcome.results,
            "accepted": accepted,
            "providers": list(getattr(outcome, "providers", None) or []),
            "cursor": outcome.cursor,
        }

    def _snippet_sources(
        self, question: str, results: list[dict[str, str]]
    ) -> list[sourcing.AnswerSource]:
        """Accepted sentences from the results alone, without reading pages."""
        candidates = [
            {
                "text": item.get("snippet") or "",
                "url": item.get("url") or "",
                "context": item.get("title") or "",
                "origin": "snippet",
            }
            for item in results
        ]
        return sourcing.sources_that_answer(question, candidates)

    async def _official_sources(
        self, question: str, *, deadline: float | None = None
    ) -> list[sourcing.AnswerSource]:
        """The answer read off the publisher's own page, if it is there."""
        found: list[sourcing.AnswerSource] = []
        for product, url in web_search.official_pages(question):
            loop = asyncio.get_running_loop()
            if deadline is not None and loop.time() > deadline:
                break
            lines: list[str] = []
            try:
                lines = await web_search.read_official_prices(url, limit=8)
            except Exception as exc:  # a page read never blocks a reply
                logger.info("official price read failed: %s", type(exc).__name__)
            if not lines:
                try:
                    lines = await web_search.read_number_sentences(url, limit=8)
                except Exception as exc:
                    logger.info("official page read failed: %s", type(exc).__name__)
            # The page's own product is the context for its figures. Using
            # the question here would make every row on the page pass the
            # product test, including a row for another tier.
            context = web_search.product_context(product)
            candidates = [
                {
                    "text": line,
                    "url": url,
                    "context": context,
                    "origin": "official",
                }
                for line in lines
            ]
            found.extend(sourcing.sources_that_answer(question, candidates))
        return found

    async def _accepted_sources(
        self,
        question: str,
        results: list[dict[str, str]],
        *,
        deadline: float | None = None,
    ) -> list[sourcing.AnswerSource]:
        """Read the pages and keep only the sentences that answer the question."""
        candidates: list[dict[str, object]] = [
            {
                "text": item.get("snippet") or "",
                "url": item.get("url") or "",
                "context": item.get("title") or "",
                "origin": "snippet",
            }
            for item in results
        ]
        try:
            candidates.extend(
                await web_search.read_pages(results, deadline=deadline)
            )
        except Exception as exc:  # a page read never blocks a reply
            logger.info("page read skipped: %s", type(exc).__name__)
        return sourcing.sources_that_answer(question, candidates)

    async def _queue_search_followup(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        question: str,
        cursor: Any,
    ) -> None:
        """Hand the rest of the search to the worker. Never blocks a reply."""
        try:
            from app.search_followup import queue_followup

            async with self.session.begin_nested():
                await queue_followup(
                    self.session,
                    owner_id=owner_id,
                    connector_account_id=connector_account_id,
                    recipient_id=recipient_id,
                    provider=provider,
                    question=question,
                    cursor=cursor,
                )
        except Exception as exc:
            logger.info("search follow-up not queued: %s", type(exc).__name__)

    async def continue_search(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        question: str,
        cursor: Any,
        round_no: int = 1,
    ) -> dict[str, Any]:
        """The next phase of a search that did not finish inside the reply.

        Same code as a normal answer, from the cursor the reply stopped at,
        so the wording and the guards cannot drift apart. Returns "running"
        with a new cursor when there is still more to try.
        """
        loop = asyncio.get_running_loop()
        deadline = loop.time() + web_search.SEARCH_BUDGET_SECONDS
        try:
            outcome = await web_search.search_outcome(
                question,
                start=cursor,
                extended=True,
                relevant=web_search.wants_numbers(question),
            )
        except Exception as exc:
            logger.info("follow-up search failed: %s", type(exc).__name__)
            outcome = web_search.SearchOutcome("failed", [])

        number_question = web_search.wants_numbers(question)
        if outcome.status == "running" and number_question:
            if round_no < web_search.MAX_FOLLOWUP_ROUNDS:
                return {
                    "status": "running",
                    "cursor": outcome.cursor,
                    "round_no": round_no,
                }

        accepted: list[sourcing.AnswerSource] = []
        if outcome.results and number_question:
            accepted = await self._accepted_sources(
                question, outcome.results, deadline=deadline
            )

        reply = await self._ask(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            inbound_text=question,
            provider=provider,
            prepared={
                "status": outcome.status,
                "results": outcome.results,
                "accepted": accepted,
            },
        )
        reply = clean_reply(reply.strip())
        if not reply:
            reply = grounding.HONEST_UNCERTAIN

        draft = await self._create_draft(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=reply[:MAX_REPLY_CHARACTERS],
            idempotency_key=(
                f"search-followup:{provider}:{recipient_id}:"
                f"{_question_key(question)}:{round_no}"
            ),
        )
        if draft.get("status") != "failed":
            await self._auto_approve_own_chat(draft, recipient_id=recipient_id)
        return {"status": "answered", "reply": reply, **draft}

    async def answer_from_banks(self, *, question: str) -> str | None:
        """A textbook question answered from the banks, with its book and page.

        This runs where the search has already given up. A candidate is only
        used when one cheap call says «نعم» to it answering the question;
        anything else, including a waffling reply, leaves the honest line in
        place. The call runs at temperature zero so the same question and the
        same banks give the same reply.
        """
        if not question.strip():
            return None
        try:
            candidates = banks.search(question, limit=banks.RERANK_LIMIT)
        except Exception as exc:  # the banks must never break a reply
            logger.warning("banks unavailable: %s", type(exc).__name__)
            return None
        if not candidates:
            return None
        client = self.client()

        async def ask(prompt: str) -> str:
            return await client.complete(
                [ChatMessage(role="user", content=prompt)],
                temperature=0.0,
            )

        try:
            return await banks.answer(question, ask)
        except Exception as exc:
            logger.warning("banks rerank skipped: %s", type(exc).__name__)
            return None

    async def answer_from_banks_detailed(
        self, *, question: str, memory: dict | None = None
    ) -> tuple[str | None, str | None]:
        """The bank answer and the topic it came from.

        `memory` is one student's memory row. It changes one thing only: when
        this student already asked about the same topic, the reply opens with
        a line tying it to the earlier one. Which item answers the question is
        decided exactly as before, so a student with memory and a student
        without get the same answer.
        """
        if not question.strip():
            return None, None
        client = self.client()

        async def ask(prompt: str) -> str:
            return await client.complete(
                [ChatMessage(role="user", content=prompt)],
                temperature=0.0,
            )

        from app import student_memory

        search_question = student_memory.search_text(question, memory)
        try:
            hit = await banks.answer_hit(
                question, ask, search_question=search_question
            )
        except Exception as exc:
            logger.warning("banks rerank skipped: %s", type(exc).__name__)
            return None, None
        if hit is None:
            return None, None
        from app import student_memory

        topic = student_memory.topic_for(hit.bank_name, hit.leaf)
        # Length follows what this student asked for. The item and the answer
        # line are the same either way; a short preference only drops the
        # explanation around them.
        if student_memory.effective_detail(memory, question) == "short":
            reply = banks.compose_short(hit)
        else:
            reply = banks.compose(hit)
        if memory:

            line = student_memory.context_line(memory, topic)
            if line:
                reply = f"{line}\n{reply}"
        return reply, topic

    async def answer_by_calculation(self, *, question: str) -> str | None:
        """A numeric question worked out by the calculator, or None.

        Only reached when no bank item answered. The model proposes the
        steps; `app.calc` does the arithmetic and refuses anything that is
        not arithmetic, so a wrong sum cannot come out of here.
        """
        from app import calc

        if not calc.looks_numeric(question):
            return None
        client = self.client()

        async def ask(prompt: str) -> str:
            return await client.complete(
                [ChatMessage(role="user", content=prompt)],
                temperature=0.0,
            )

        return await calc.solve(question, ask)

    async def finish_with_honest_line(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        question: str,
        line: str | None = None,
    ) -> dict[str, Any]:
        """The last word when a search can no longer continue.

        The idempotency key is stable per question and recipient, so however
        many times the worker gives up, he gets this line once, at the end,
        and never instead of an answer that was actually found.
        """
        reply = line or grounding.HONEST_UNCERTAIN
        # A different line for the same question needs its own key, or the
        # draft for the first ask swallows the second one as a duplicate.
        kind = "search-again" if line else "search-final"
        draft = await self._create_draft(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=reply[:MAX_REPLY_CHARACTERS],
            idempotency_key=(
                f"{kind}:{provider}:{recipient_id}:"
                f"{_question_key(question)}"
            ),
        )
        if draft.get("status") != "failed":
            await self._auto_approve_own_chat(draft, recipient_id=recipient_id)
        return {"status": "answered", "reply": reply, **draft}

    async def _owner_name(self, owner_id: UUID) -> str | None:
        result = await self.session.execute(
            text(
                """
                SELECT display_name
                FROM public.kemet_users
                WHERE id = :owner_id
                LIMIT 1
                """
            ),
            {"owner_id": owner_id},
        )
        row = result.mappings().first()
        name = (row or {}).get("display_name")
        return str(name).strip() if name else None

    def _evidence_for(
        self,
        *,
        inbound_text: str | None,
        owner_name: str | None,
        memories: list[dict] | tuple,
        history: list[dict] | tuple,
    ) -> list:
        """The sentences the ledger may weigh, each tagged with its class.

        His own message and his earlier turns are his words; what the app
        remembers was learned from him, so it is his words too. What the app
        said back is ours and proves nothing on its own.
        """
        evidence: list = []
        if inbound_text:
            evidence.append(
                claim_ledger.Evidence(inbound_text, claim_ledger.HIS_WORDS)
            )
        if owner_name:
            evidence.append(
                claim_ledger.Evidence(owner_name, claim_ledger.HIS_WORDS)
            )
        for item in memories:
            evidence.append(
                claim_ledger.Evidence(
                    str(item.get("content") or ""), claim_ledger.HIS_WORDS
                )
            )
        for turn in history:
            kind = (
                claim_ledger.HIS_WORDS
                if turn.get("direction") == "inbound"
                else claim_ledger.OUR_REPLY
            )
            evidence.append(
                claim_ledger.Evidence(str(turn.get("text") or ""), kind)
            )
        return evidence

    async def _history(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
    ) -> list[dict[str, str]]:
        """The window the prompt gets: the count-limited turns, then the ceiling.

        The count stays as the database upper bound; the token ceiling is what
        actually protects the prompt on a long conversation.
        """
        rows = await self._history_unbudgeted(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
        )
        kept = history_budget.trim(rows, budget=self._history_token_budget)
        removed = history_budget.dropped(rows, kept)
        if removed:
            logger.info(
                "history window trimmed",
                extra={"dropped_turns": removed, "kept_turns": len(kept)},
            )
        return kept

    async def _history_unbudgeted(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
    ) -> list[dict[str, str]]:
        if self._history_turns <= 0:
            return []

        # Unified mode: the model sees the whole conversation with the person,
        # not only the channel this message arrived on.
        if unified.enabled(self.settings):
            person_id = await unified.person_for_recipient(
                self.session,
                owner_id=owner_id,
                recipient_id=recipient_id,
            )
            if person_id is not None:
                return await self._person_history(
                    owner_id=owner_id,
                    person_id=person_id,
                )

        result = await self.session.execute(
            text(
                """
                SELECT direction, body, created_at
                FROM (
                    SELECT
                        'inbound' AS direction,
                        COALESCE(body, '') AS body,
                        created_at
                    FROM public.kemet_inbound_messages
                    WHERE owner_id = :owner_id
                      AND connector_account_id = :connector_account_id
                      AND recipient_id = :recipient_id
                    UNION ALL
                    SELECT
                        'outbound' AS direction,
                        COALESCE(payload ->> 'text', '') AS body,
                        created_at
                    FROM public.kemet_connector_outbox
                    WHERE owner_id = :owner_id
                      AND connector_account_id = :connector_account_id
                      AND recipient_id = :recipient_id
                      AND message_kind = 'text'
                ) AS turns
                WHERE body <> ''
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {
                "owner_id": owner_id,
                "connector_account_id": connector_account_id,
                "recipient_id": recipient_id,
                "limit": self._history_turns,
            },
        )

        rows = list(result.mappings().all())
        rows.reverse()
        return [
            {"direction": str(row["direction"]), "text": str(row["body"])}
            for row in rows
        ]

    async def _person_history(
        self,
        *,
        owner_id: UUID,
        person_id: UUID,
    ) -> list[dict[str, str]]:
        """
        Every turn with one person, whichever surface carried it.

        A fan-out reply is stored once per channel, so the rows are collapsed
        by turn: the model reads the conversation, not the same answer twice.
        """
        result = await self.session.execute(
            text(
                """
                WITH person_recipients AS (
                    SELECT id
                    FROM public.kemet_trusted_recipients
                    WHERE owner_id = :owner_id
                      AND COALESCE(person_id, id) = :person_id
                ),
                inbound AS (
                    SELECT DISTINCT ON (COALESCE(i.turn_id, i.id))
                        'inbound'::text AS direction,
                        COALESCE(i.body, i.transcript, '') AS body,
                        i.created_at
                    FROM public.kemet_inbound_messages AS i
                    WHERE i.owner_id = :owner_id
                      AND i.recipient_id IN (
                          SELECT id FROM person_recipients
                      )
                    ORDER BY COALESCE(i.turn_id, i.id), i.created_at
                ),
                outbound AS (
                    SELECT DISTINCT ON (COALESCE(o.turn_id, o.id))
                        'outbound'::text AS direction,
                        COALESCE(o.payload ->> 'text', '') AS body,
                        o.created_at
                    FROM public.kemet_connector_outbox AS o
                    WHERE o.owner_id = :owner_id
                      AND o.recipient_id IN (
                          SELECT id FROM person_recipients
                      )
                      AND o.message_kind = 'text'
                    ORDER BY COALESCE(o.turn_id, o.id), o.created_at
                )
                SELECT direction, body, created_at
                FROM (
                    SELECT * FROM inbound
                    UNION ALL
                    SELECT * FROM outbound
                ) AS turns
                WHERE body <> ''
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {
                "owner_id": owner_id,
                "person_id": person_id,
                "limit": self._history_turns,
            },
        )

        rows = list(result.mappings().all())
        rows.reverse()
        return [
            {"direction": str(row["direction"]), "text": str(row["body"])}
            for row in rows
        ]

    async def _remember_turn(
        self,
        *,
        owner_id: UUID,
        text_body: str,
        provider: str,
        recipient_id: Any,
        message_id: str | None = None,
        turn_id: str | None = None,
    ) -> None:
        text_body = text_body.strip()
        if len(text_body) < MIN_TEXT_FOR_MEMORY:
            return False

        # A retry of a message that is already remembered writes nothing. The
        # provider resends a message it did not see answered, and the first
        # attempt already kept what he said; a second copy reads as him
        # having said the same thing twice.
        if message_id and await self._already_remembered(
            owner_id, memory_type=MEMORY_TYPE_TURN, message_id=message_id
        ):
            return False

        try:
            await MemoryRepository(self.session).create(
                owner_id=owner_id,
                memory_type=MEMORY_TYPE_TURN,
                content=text_body[:12000],
                metadata={
                    "source": "inbound",
                    "provider": provider,
                    "recipient_id": str(recipient_id),
                    # Where this came from, so a remembered statement can be
                    # traced back to the message that said it.
                    "source_message_id": message_id,
                    "turn_id": str(turn_id) if turn_id else None,
                    # إمتى اتقالت. الرسالة بتتسجل وقت وصولها، فالوقت ده هو وقت
                    # كلامه مش وقت استخراج الحقيقة بعدين.
                    "said_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        except Exception as exc:  # memory must never block the reply
            logger.warning("memory write failed: %s", redact.scrub(exc))
            await self.session.rollback()
            return False
        return True

    async def _already_remembered(
        self,
        owner_id: UUID,
        *,
        memory_type: str,
        message_id: str | None = None,
        content: str | None = None,
    ) -> bool:
        """Is this already kept, by the message it came from or by its text?

        The message id catches a provider resending the same message; the
        content catches the same fact being extracted again from a retry.
        """
        clauses = ["owner_id = :owner_id", "memory_type = :memory_type", "deleted_at IS NULL"]
        params: dict[str, Any] = {"owner_id": owner_id, "memory_type": memory_type}
        if message_id:
            clauses.append("metadata->>'source_message_id' = :message_id")
            params["message_id"] = message_id
        if content:
            clauses.append("content = :content")
            params["content"] = content
        if len(clauses) == 3:
            return False
        result = await self.session.execute(
            text(
                "SELECT 1 FROM public.kemet_memory_items WHERE "
                + " AND ".join(clauses)
                + " LIMIT 1"
            ),
            params,
        )
        return result.first() is not None

    async def _extract_facts(
        self,
        *,
        owner_id: UUID,
        text_body: str,
        provider: str,
        recipient_id: Any,
        message_id: str | None = None,
        said_at: str | None = None,
    ) -> None:
        said_at = said_at or datetime.now(timezone.utc).isoformat()
        try:
            answer = await self.client().complete(
                build_extraction_messages(text=text_body)
            )
        except (BrainError, BrainNotConfigured) as exc:
            logger.info("memory extraction skipped: %s", redact.scrub(exc))
            return

        # فكرة MetaGPT (MIT): قبل ما الحقيقة تتخزن، تتقيّم أهميتها ١-١٠،
        # ونداء واحد بيقيّم دفعة التيرن كلها مش حقيقة حقيقة. الأهمية المجهولة
        # بتتحفظ — التقييم اللي يفشل مايضيّعش ذكرى. (١٩ ديسمبر ٢٠٢٦)
        facts = parse_facts(answer, source_text=text_body)
        scores = await memory_importance.score(self.client(), facts)
        for fact, importance in zip(facts, scores):
            if not memory_importance.keep(importance):
                logger.info("memory skipped as unimportant")
                continue
            if await self._already_remembered(
                owner_id, memory_type=MEMORY_TYPE_FACT, content=fact
            ):
                continue
            try:
                await MemoryRepository(self.session).create(
                    owner_id=owner_id,
                    memory_type=MEMORY_TYPE_FACT,
                    content=fact,
                    metadata={
                        "source": "brain_extraction",
                        "provider": provider,
                        "recipient_id": str(recipient_id),
                        "source_message_id": message_id,
                        # الحقيقة اتقالت في نفس لحظة الرسالة اللي اتستخرجت منها.
                        "said_at": said_at,
                        # درجة أهميتها وقت التخزين (None = التقييم فشل).
                        "importance": importance,
                    },
                )
            except Exception as exc:
                logger.warning("memory write failed: %s", redact.scrub(exc))
                await self.session.rollback()
                return

    async def _deliver_reply(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        text_body: str,
        idempotency_key: str,
        turn_id: str | None = None,
        unified_mode: bool | None = None,
    ) -> dict[str, Any]:
        """
        Turn one answer into outbox drafts.

        Per-channel (the default): a single draft on the surface the question
        came from. Unified: one draft per channel of the person, so the same
        answer reaches the app, WhatsApp and Telegram.

        The single-channel draft is the safety net. If the unified fan-out
        raises, or drafts nothing at all, the question is still answered on
        the surface it came from, exactly as it is with the switch off.
        """
        use_unified = unified.enabled(self.settings)
        if unified_mode is not None:
            use_unified = use_unified and unified_mode

        if use_unified:
            try:
                result = await self._deliver_unified(
                    owner_id=owner_id,
                    connector_account_id=connector_account_id,
                    recipient_id=recipient_id,
                    provider=provider,
                    text_body=text_body,
                    idempotency_key=idempotency_key,
                    turn_id=turn_id,
                )
            except Exception as exc:  # a broken fan-out must not silence a reply
                logger.warning(
                    "unified fan-out failed, answering on %s only: %s",
                    provider,
                    type(exc).__name__,
                )
                try:
                    await self.session.rollback()
                except Exception:  # pragma: no cover - rollback is best effort
                    logger.warning("rollback after fan-out failure failed")
            else:
                if result.get("outbox_id"):
                    return result
                logger.warning(
                    "unified fan-out drafted nothing, answering on %s only",
                    provider,
                )

        return await self._deliver_single(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=text_body,
            idempotency_key=idempotency_key,
        )

    async def _deliver_single(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        text_body: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """The switch-off path: one draft on the surface the question came from."""
        draft = await self._create_draft(
            owner_id=owner_id,
            connector_account_id=connector_account_id,
            recipient_id=recipient_id,
            provider=provider,
            text_body=text_body,
            idempotency_key=idempotency_key,
        )
        if draft.get("status") == "failed":
            return draft
        await self._auto_approve_own_chat(draft, recipient_id=recipient_id)
        return {
            "status": "drafted",
            "outbox_id": draft.get("outbox_id"),
            "payload_digest": draft.get("payload_digest"),
            "drafts": [
                {
                    "provider": provider,
                    "recipient_id": str(recipient_id),
                    "outbox_id": draft.get("outbox_id"),
                    "status": "approved",
                }
            ],
            "skipped": [],
        }

    async def _deliver_unified(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        text_body: str,
        idempotency_key: str,
        turn_id: str | None,
    ) -> dict[str, Any]:
        """One draft per channel of the person the question came from."""
        person_id = await unified.person_for_recipient(
            self.session,
            owner_id=owner_id,
            recipient_id=recipient_id,
        )
        if person_id is None:
            return {"status": "failed", "error": "recipient is not trusted"}

        channels = await unified.channels_for_person(
            self.session,
            owner_id=owner_id,
            person_id=person_id,
        )

        # The app is the third surface: the same one answer is written into the
        # person's app thread. Only a turn can carry it, because the turn id is
        # what stops a retried fan-out writing the reply twice.
        app_reply: dict[str, Any] | None = None
        if turn_id and unified.app_surface_enabled(self.settings, owner_id):
            app_reply = await unified.write_app_reply(
                self.session,
                owner_id=owner_id,
                person_id=person_id,
                turn_id=turn_id,
                body=text_body,
                status="approved" if str(person_id) == str(owner_id) else "draft",
            )

        drafts: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        first_outbox = None
        first_digest = None

        for channel in channels:
            channel_provider = str(channel["provider"])

            # Meta refuses a free-form message outside the 24-hour window the
            # person's own message opens. Recording the skip beats failing a
            # send the provider will reject.
            if channel_provider == "whatsapp" and not unified.whatsapp_window_open(
                channel
            ):
                skipped.append(
                    {
                        "provider": "whatsapp",
                        "reason": unified.window_note(channel),
                    }
                )
                continue

            key = (
                f"turn:{turn_id}:{channel['id']}"
                if turn_id
                else f"{idempotency_key}:{channel['id']}"
            )

            draft = await self._create_draft(
                owner_id=owner_id,
                connector_account_id=UUID(str(channel["connector_account_id"])),
                recipient_id=channel["id"],
                provider=channel_provider,
                text_body=text_body,
                idempotency_key=key,
                turn_id=turn_id,
            )

            if draft.get("status") == "failed":
                drafts.append(
                    {
                        "provider": channel_provider,
                        "recipient_id": str(channel["id"]),
                        "status": "failed",
                        "error": draft.get("error"),
                    }
                )
                continue

            await self._auto_approve_own_chat(draft, recipient_id=channel["id"])

            drafts.append(
                {
                    "provider": channel_provider,
                    "recipient_id": str(channel["id"]),
                    "outbox_id": draft.get("outbox_id"),
                    "status": "approved",
                }
            )

            if first_outbox is None:
                first_outbox = draft.get("outbox_id")
                first_digest = draft.get("payload_digest")

        delivered = [item for item in drafts if item.get("outbox_id")]

        # One line per turn: what was drafted for which surface, and what was
        # skipped. Reads back from the deployment logs without a shell.
        logger.info(
            "turn %s fan-out drafts=%s skipped=%s",
            turn_id,
            [
                (
                    item.get("provider"),
                    item.get("recipient_id"),
                    item.get("outbox_id"),
                    item.get("status"),
                )
                for item in drafts
            ],
            skipped,
        )

        note = unified.note_from_delivery(
            {"drafts": drafts, "skipped": skipped},
            app_status=(app_reply or {}).get("message_status"),
        )

        # The app shows the line under the reply, so the note is stored on the
        # message itself, not only in the turn.
        if app_reply and app_reply.get("message_id"):
            await unified.record_delivery_note(
                self.session,
                owner_id=owner_id,
                message_id=app_reply["message_id"],
                note=note,
            )

        return {
            "status": "drafted" if delivered else "skipped",
            "outbox_id": first_outbox,
            "payload_digest": first_digest,
            "drafts": drafts,
            "skipped": skipped,
            "app": app_reply,
            "delivery_note": note,
            "delivery_line": unified.delivery_line(note),
        }

    async def _maybe_answer_provenance(
        self, *, owner_id: UUID, text_body: str, turn_id: str | None
    ) -> str | None:
        """The stored source for the reply he is asking about, or None.

        A failure here must never cost him an answer: the question then goes
        to the model like any other.
        """
        if not provenance.asks_for_source(text_body):
            return None
        try:
            return await provenance.answer(
                self.session,
                owner_id=owner_id,
                question=text_body,
                current_turn=turn_id,
            )
        except Exception as exc:  # noqa: BLE001 - fall through to the model
            logger.warning(
                "provenance read failed, answering normally: %s",
                type(exc).__name__,
            )
            try:
                await self.session.rollback()
            except Exception:  # pragma: no cover - best effort
                logger.warning("rollback after provenance failure failed")
            return None

    async def _close_turn(
        self,
        turn_id: str | None,
        delivery: dict[str, Any] | None,
        reply_text: str | None,
        *,
        status: str | None = None,
    ) -> None:
        """Record what the turn ended as. Never breaks the reply."""
        if not turn_id:
            return

        final = status or (
            "answered"
            if (delivery or {}).get("status") == "drafted"
            else "failed"
        )

        try:
            await unified.finish_turn(
                self.session,
                turn_id=turn_id,
                status=final,
                reply_text=reply_text,
                delivery_note=(
                    {
                        "drafts": (delivery or {}).get("drafts", []),
                        "skipped": (delivery or {}).get("skipped", []),
                    }
                    if delivery
                    else None
                ),
            )
            await self.session.commit()
        except Exception as exc:
            await self.session.rollback()
            logger.warning("turn close skipped: %s", type(exc).__name__)

    async def _create_draft(
        self,
        *,
        owner_id: UUID,
        connector_account_id: UUID,
        recipient_id: Any,
        provider: str,
        text_body: str,
        idempotency_key: str,
        turn_id: str | None = None,
    ) -> dict[str, Any]:
        # A body KEMET has not verified never reaches him. An answer that only
        # existed to point at one is replaced by the honest line rather than
        # sent with a hole in it.
        # نص مزوّد أو استثناء مش رد: بيتحوّل لسطر مصري قبل أي حاجة تانية.
        # (١٩ ديسمبر ٢٠٢٦ — الطالب شاف رسالة كلاودفلير عن خطة مدفوعة.)
        text_body = reply_guard.scrub_provider_text(text_body)
        # تعليق «من معرفتي العامة» مابيطلعش للطالب: مفيش مصدر = مفيش كلام عن
        # المصدر خالص. (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦.)
        text_body = reply_hygiene.strip_grounding_tail(text_body)
        scrubbed = institutions.scrub(text_body)
        text_body = scrubbed if scrubbed is not None else grounding.HONEST_UNCERTAIN

        repository = OutboxRepository(self.session)

        try:
            record = await repository.create_draft(
                owner_id=owner_id,
                connector_account_id=connector_account_id,
                recipient_id=recipient_id,
                provider=provider,
                message_kind="text",
                payload={"text": text_body},
                idempotency_key=idempotency_key,
                turn_id=turn_id,
            )
            await self.session.commit()
        except (OutboxConflict, OutboxError) as exc:
            logger.warning("draft creation failed: %s", redact.scrub(exc))
            await self.session.rollback()
            return {"status": "failed", "error": str(exc)}

        outbox_id = (
            record["id"] if isinstance(record, dict) else record.id
        )
        digest = (
            record["payload_digest"]
            if isinstance(record, dict)
            else getattr(record, "payload_digest", None)
        )

        return {
            "outbox_id": str(outbox_id),
            "payload_digest": digest,
        }
