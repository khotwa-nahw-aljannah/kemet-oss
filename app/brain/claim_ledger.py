"""The claim ledger: what a reply asserts, and what backs each assertion.

A claim is one atomic, checkable assertion in a reply: a price, a date, a
count, an availability statement, a named fact about the thing he asked
about. Greetings, questions back to him, advice and instructions are not
claims. Extraction is deterministic, on the final reply text, with the same
normalisers the source gate already uses, so there is no second model call,
no added latency and no new cost.

Every claim is recorded with the source sentences that carry it, or recorded
as unsourced. An unsourced checkable claim is not sent as fact: it is dropped
from the reply before it goes out, and the ledger keeps the record of what
was dropped and why. The gate that decides whether a number may appear at
all is untouched: this records alongside it, and a test holds the two to the
same verdict.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from typing import Any, Sequence
from uuid import UUID

from sqlalchemy import text

from app.brain import claims as him_claims
from app.brain import grounding, number_words, sourcing

logger = logging.getLogger(__name__)

# A broken ledger must never cost him a reply, and it must never be able to
# hide: every failure is counted here and reported on /ops/claims.
_FAILURES = {"count": 0, "last_error": None}


def failure_count() -> int:
    return int(_FAILURES["count"])


def last_failure() -> str | None:
    return _FAILURES["last_error"]

SENTENCE_SPLIT = re.compile(r"(?<=[.!؟?؛;\n])\s+")

MONEY = "money"
DATE = "date"
COUNT = "count"
AVAILABILITY = "availability"
NAMED_FACT = "named_fact"

CHECKABLE = (MONEY, DATE, COUNT, AVAILABILITY, NAMED_FACT)

AVAILABILITY_MARKERS = (
    "متاح", "متاحة", "متوفر", "متوفرة", "غير متاح", "مش متاح", "مش متوفر",
    "شغال", "شغالة", "ينفع", "available", "unavailable", "works in",
)

MONTH_MARKERS = (
    "يناير", "فبراير", "مارس", "ابريل", "أبريل", "مايو", "يونيو", "يوليو",
    "اغسطس", "أغسطس", "سبتمبر", "اكتوبر", "أكتوبر", "نوفمبر", "ديسمبر",
    "january", "february", "march", "april", "june", "july", "august",
    "september", "october", "november", "december",
)

# "صباح الخير" is a greeting, not a time claim, so a time word only makes a
# sentence a date when it sits next to a figure.
TIME_MARKERS = (
    "الساعة", "الساعه", "مساء", "صباح", "ظهرا", "ظهراً", "فجرا", "am", "pm",
)

RELATIVE_DAYS = (
    "النهاردة", "النهارده", "اليوم", "بكرة", "بكره", "غدا", "غداً", "امبارح",
    "أمس", "today", "tomorrow", "yesterday",
)

# A sentence that opens with one of these is telling him to do something, not
# asserting a fact, so it is not a claim.
INSTRUCTION_STARTS = (
    "جرب", "حاول", "ابعت", "اكتب", "روح", "افتح", "اختار", "استخدم", "قولي",
    "اسأل", "كلم", "اضغط", "شوف", "راجع", "ذاكر", "نظم", "حدد", "ابدأ",
    "try", "ask", "open", "use", "go", "type", "check", "pick", "start",
)

# A promise about what the app will do next is not a claim about the world.
PROMISE_MARKERS = (
    "هجهزلك", "هعملك", "هبعتلك", "هجيبلك", "هكتبلك", "هحاول", "هبدأ",
    "هذاكرلك", "هفكرلك", "هشوفلك", "i will", "i'll",
)

_DIGITS = re.compile(r"[0-9\u0660-\u0669]")

CLAIM_INSERT = text("""
    INSERT INTO public.kemet_claims
        (owner_id, turn_id, surface, sentence, claim_type, figure,
         subject_key, status)
    VALUES
        (:owner_id, :turn_id, :surface, :sentence, :claim_type, :figure,
         :subject_key, :status)
    RETURNING id
""")

SPAN_INSERT = text("""
    INSERT INTO public.kemet_claim_spans
        (claim_id, position, source_kind, url, domain, quote, quote_hash,
         evidence_hash, fetched_at)
    VALUES
        (:claim_id, :position, :source_kind, :url, :domain, :quote,
         :quote_hash, :evidence_hash, now())
""")


@dataclass(frozen=True)
class Claim:
    sentence: str
    claim_type: str
    figure: str | None
    subject_key: str | None


@dataclass(frozen=True)
class SupportSpan:
    """One sentence that carries a claim, and where it was read."""

    sentence: str
    kind: str = "web"
    url: str | None = None
    domain: str | None = None


TEXT_BASIS = "text"
INFERENCE_BASIS = "inference"


@dataclass(frozen=True)
class LedgerEntry:
    claim: Claim
    spans: tuple[Any, ...] = ()

    @property
    def sourced(self) -> bool:
        return bool(self.spans)

    @property
    def basis(self) -> str:
        """الادعاء ده مبني على إيه: نص مقروء من مصدر، ولا استنتاج من غير نص؟"""
        return TEXT_BASIS if self.spans else INFERENCE_BASIS

    def basis_line(self) -> str:
        """سطر عربي واحد يقول الأساس، للمستخدم مش للوج."""
        if not self.spans:
            return "الأساس: استنتاج — مفيش نص من مصدر وراه."
        span = self.spans[0]
        where = getattr(span, "domain", None) or getattr(span, "url", None) or ""
        where = str(where).strip()
        if where:
            return f"الأساس: نص مقروء من {where}."
        return "الأساس: نص مقروء من مصدر."


def split_sentences(reply: str | None) -> list[str]:
    return [part.strip() for part in SENTENCE_SPLIT.split(reply or "") if part.strip()]


def _states_date(lowered: str) -> bool:
    if any(marker in lowered for marker in MONTH_MARKERS):
        return True
    if any(marker in lowered for marker in RELATIVE_DAYS):
        return True
    if re.search(r"\d{1,2}:\d{2}", lowered):
        return True
    if _DIGITS.search(lowered) and any(
        marker in lowered for marker in TIME_MARKERS
    ):
        return True
    return False


def _names_the_subject(lowered: str, question: str | None) -> bool:
    if not question:
        return False
    sentence_tokens = {token for token in sourcing.tokens(lowered) if len(token) > 2}
    question_tokens = {
        token for token in sourcing.tokens(question) if len(token) > 2
    }
    return bool(sentence_tokens & question_tokens)


def classify(sentence: str, question: str | None = None) -> str | None:
    """What kind of checkable assertion this sentence makes, if any."""
    body = (sentence or "").strip()
    if not body:
        return None
    lowered = sourcing.normalise(body)
    if not lowered.strip():
        return None
    if body.rstrip().endswith(("?", "؟")):
        return None
    words = lowered.split()
    if words and words[0] in INSTRUCTION_STARTS:
        return None
    if any(marker in lowered for marker in PROMISE_MARKERS):
        return None
    if any(marker in lowered for marker in him_claims.ABOUT_HIM_MARKERS):
        # A sentence about him is the existing reply guard's business.
        return None
    if sourcing.is_money_sentence(body):
        return MONEY
    if any(marker in lowered for marker in AVAILABILITY_MARKERS):
        return AVAILABILITY
    if _states_date(lowered):
        return DATE
    if _DIGITS.search(body):
        return COUNT
    if _names_the_subject(lowered, question):
        return NAMED_FACT
    return None


def _figure_of(sentence: str) -> str | None:
    numbers = sorted(grounding.numbers_in(sentence))
    return " ".join(numbers) if numbers else None


def _subject_key(sentence: str, question: str | None) -> str | None:
    """The thing the claim is about: the question's subject, when named.

    Only the thing the question is about can be the subject. اشتراك, سعر and
    قناة are words every sentence on the topic uses, so a Netflix page must
    not answer a Shahid question through them, and a quote that merely says
    قناة must not stand in for the product.
    """
    entity = question_entity(question)
    if not entity:
        return None
    wanted = canonical_product(entity)
    if any(
        canonical_product(token) == wanted
        for token in sourcing.tokens(sentence)
    ):
        return entity
    return None


def question_entity(question: str | None) -> str | None:
    """The thing the question is about: the product it names, if it names one.

    He puts the product first - «شاهد فيه كام قناة؟», «شاهد متاح في مصر؟» - and
    the later nouns are the attribute he is asking about, not the subject. But
    an Arabic question opens with whatever word it needs: «مش شاهد بكام؟»,
    «فين أرخص اشتراك شاهد؟», «لم شاهد بكام؟». Those openers are not a list to
    keep adding to - there is always one more - they are the shape of the
    sentence, so the rule that covers all of them is the one about the name:
    a word the alias table knows as a product is the subject wherever it sits,
    and only when the question names no product at all does the first
    surviving word stand in for it. Naming two products is arbitrary either
    way, and a question that names two ends in the honest line anyway.
    """
    entities = entity_tokens(question)
    if not entities:
        return None
    ordered = [
        token for token in sourcing.tokens(question or "") if token in entities
    ]
    for token in ordered:
        if canonical_product(token) in PRODUCT_ALIASES:
            return token
    if ordered:
        return ordered[0]
    return sorted(entities)[0]


def build_claim(sentence: str, claim_type: str, question: str | None) -> Claim:
    return Claim(
        sentence=sentence,
        claim_type=claim_type,
        figure=_figure_of(sentence),
        subject_key=_subject_key(sentence, question),
    )


def _carries_subject(claim: Claim, text: str) -> bool:
    """Does this sentence talk about the thing the claim is about?"""
    if not claim.subject_key:
        return False
    wanted = canonical_product(claim.subject_key)
    return any(
        canonical_product(token) == wanted for token in sourcing.tokens(text)
    )


def _same_text(left: str, right: str) -> bool:
    return sourcing.normalise(left) == sourcing.normalise(right)


# --- what a sentence is, and therefore what it can prove -------------------

WEB = "web"              # a source sentence the gate already accepted
HIS_WORDS = "his_words"  # something he said, or what the app remembers of his
OUR_REPLY = "our_reply"  # our own prose: admitted to nothing


@dataclass(frozen=True)
class Evidence:
    """One candidate sentence, with the class that decides what it can prove."""

    text: str
    kind: str = WEB
    url: str | None = None
    domain: str | None = None


# Stems of the nouns that are his own life rather than the world's business.
PERSONAL_STEMS = (
    "امتحان", "ميعاد", "مذاكر", "درس", "كورس", "صحاب", "اهل", "أهل", "بيت",
    "حيات", "مصروف", "فلوس", "مدرسه", "مدرسه", "جامع", "تليفون", "موبايل",
    "اجازه", "اجازة", "نوم", "تمرين", "جيم", "شغل",
)
PERSONAL_WORDS = ("انا", "أنا", "عندي", "معايا", "ليا", "عندنا", "نفسي", "حياتي")

# What he pays is a fact about his own spending, and his words are the only
# authority for it. The marker has to be in the question and in the evidence:
# a question about his spending answered by a price page, or a price question
# answered by what he happens to pay, are both wrong.
# Secondary signal only. The defence is person_marker plus the question's
# own intent: a price question is about the world, and a money claim whose
# payer is him answers a question that is not asking a price.
SPENDING_MARKERS = ("بدفع", "بادفع", "بصرف", "مصروفي", "حسابي", "بتحاسبني")

# Verbs whose subject is the payer: I pay, you pay, it costs me/you. The
# person lives in the inflection, not in a keyword, so these are stems.
PERSON_VERBS = (
    "بدفع", "بادفع", "بتدفع", "بيدفع", "بصرف", "بتصرف", "بيصرف",
    "بكلف", "بتكلف", "بيكلف", "بحاسب", "بتتحاسب", "بيتحاسب", "بخصم",
    "بتخصم", "بيخصم", "بستقطع", "بيستقطع", "بيدخل", "بيطلع", "بيتخصم",
)

# Function words that survive the profile's filters and name nothing.
_FUNCTION_WORDS = {
    "منه", "منها", "فيه", "فيها", "عليه", "عليها", "وانا", "وانت", "كمان",
    "تاني", "بردو", "برضو", "يعني", "لسه", "بتاع", "بتاعه", "بتاعة", "بعد",
    "قبل", "عشان", "علشان", "لكن", "بس",
}

# The same product, spelled the way the web spells it. «SHAHID» and «شاهدنت»
# are the thing a شاهد question is about; Netflix is never an alias of Shahid,
# and the map is the only place a spelling can become another product.
PRODUCT_ALIASES = {
    "شاهد": ("شاهد", "شاهدنت", "شاهد نت", "shahid", "shahidnet", "shahid net"),
    "نتفليكس": ("نتفليكس", "نتفلكس", "نيتفليكس", "netflix"),
    # The two other products with a publisher's own price page. Without them
    # the alias join «يوتيوب youtube» stays two words, the page test sees two
    # names where there is one product, and the publisher's own page is
    # refused - the same regression by another route.
    "يوتيوب": ("يوتيوب", "youtube"),
    "سبوتيفاي": ("سبوتيفاي", "spotify"),
    # Products that do not have a publisher's price page yet but whose two
    # spellings must be one name the moment they do: «أون OSN», «وي WE»,
    # «تود TOD». Without the pair a page product is two names, the equality
    # test refuses it, and the price goes missing silently.
    "أون": ("أون", "osn"),
    "وي": ("وي", "we"),
    "تود": ("تود", "tod"),
    # A product the question can name beside another one. Without the entry a
    # two-product question reads as a one-product question, and the other
    # product's own page is allowed to answer it.
    "أنغامي": ("أنغامي", "anghami"),
}

_ALIAS_INDEX = {
    sourcing.normalise(alias).replace(" ", "").lower(): canonical
    for canonical, aliases in PRODUCT_ALIASES.items()
    for alias in aliases
}


# Arabic glues the conjunction to the word it joins: a sentence naming two
# products spells the second one «وشاهد», and the question spells it the same
# way. The joined token is not in the alias table, so the second product was
# invisible - the sentence that names both could not satisfy the rule that it
# carry both, and a neighbour that is a product read as an ordinary word.
_CONJUNCTION_PREFIXES = ("او", "و", "ف")

# Product names that are also common Arabic words in ordinary use. A joined
# spelling of one of these is read as the verb and names nothing.
_NEVER_JOINED = {"تود", "شاهد"}


def canonical_product(token: str | None) -> str | None:
    """The product a spelling names, if the map knows it."""
    if not token:
        return None
    key = sourcing.normalise(token).replace(" ", "").lower()
    known = _ALIAS_INDEX.get(key)
    if known is not None:
        return known
    # Only a remainder the table knows is joined, and only when the token is
    # not itself a product: «وي» is WE, and stripping its «و» would leave the
    # letter «ي». «أو» is folded to «او» by the normaliser, so it is tried
    # before the bare «و».
    for prefix in _CONJUNCTION_PREFIXES:
        if len(key) > len(prefix) and key.startswith(prefix):
            resolved = _ALIAS_INDEX.get(key[len(prefix):])
            # Two product names are also ordinary Arabic words, and no position
            # tells the two readings apart: «وتود تعرف» is the verb "and you
            # wish", «وتود» is not TOD; «وشاهد 79 جنيه» in a list is the verb
            # "and watch", not Shahid. Position cannot disambiguate a
            # homograph, so these two are never joined. The cost is that a
            # list sentence names one product instead of two, which refuses
            # rather than sources a figure.
            if resolved is not None and resolved not in _NEVER_JOINED:
                return resolved
    return token


_DATE_WORDS = {
    sourcing._bare(marker)
    for marker in MONTH_MARKERS + RELATIVE_DAYS + TIME_MARKERS
}


def _is_personal_token(token: str) -> bool:
    return any(
        token.startswith(stem) or token.startswith("ال" + stem)
        for stem in PERSONAL_STEMS
    )


def personal_marker(text: str | None) -> bool:
    """Does this sentence carry a positive sign that it is about him?

    Absence of an entity is not a sign that a claim is about him: «المنصة
    فيها 40 قناة» names nothing, and it is still a claim about the world. Only
    a first-person word or one of his own nouns makes a claim personal.
    """
    normalised = sourcing.normalise(text)
    if any(f" {word} " in f" {normalised} " for word in PERSONAL_WORDS):
        return True
    return any(_is_personal_token(token) for token in sourcing.tokens(normalised))


def entity_tokens(question: str | None) -> set[str]:
    """The things the question is about, as opposed to its generic words."""
    found: set[str] = set()
    for token in sourcing.question_profile(question).product_tokens:
        if token in _DATE_WORDS or token in _FUNCTION_WORDS:
            continue
        if any(token.startswith(marker) for marker in SPENDING_MARKERS):
            continue
        if any(token.startswith(stem) for stem in PERSON_VERBS):
            # A verb of paying is not a product, however the sentence inflects.
            continue
        if token in PERSONAL_WORDS or token in ("مني", "عني", "ليا", "ليه"):
            continue
        if _is_personal_token(token):
            continue
        found.add(token)
    return found


def person_marker(text: str | None) -> bool:
    """Is the payer in this sentence him?

    The person is in the inflection, so this reads it there: a verb of paying
    or costing, or an object pronoun that means "me", or one of his own nouns.
    A sentence about receiving messages is not about what he pays, which is
    why «بستلم» is not one of these verbs.
    """
    normalised = sourcing.normalise(text)
    padded = f" {normalised} "
    if any(f" {word} " in padded for word in PERSONAL_WORDS):
        return True
    if any(f" {word} " in padded for word in ("مني", "عني", "ليا", "ليّه")):
        return True
    for token in sourcing.tokens(normalised):
        if token.startswith(PERSON_VERBS):
            return True
        if len(token) > 3 and token.endswith("ني"):
            return True
    return False


TAX_MARKERS = (
    "شامل الضريبة", "غير شامل", "بالضريبة", "الضريبة", "ضريبة",
    "قبل الضريبة", "بعد الضريبة",
)


def asks_about_tax(question: str | None) -> bool:
    """Does the question ask for a tax-inclusive or tax-exclusive figure?

    Nothing in the ledger records which, so this question cannot be answered
    with a number: the figure would arrive carrying a meaning no source gave
    it. Reading it is a marker test, because the words are the whole question.
    """
    text = (question or "").strip()
    return any(sourcing.has_marker(text, marker) for marker in TAX_MARKERS)


def identity_of(text: str | None) -> set[str]:
    """The canonical products a name resolves to, in any spelling it came in.

    «نتفليكس netflix» is one product written twice, which is why page_product
    carries both: identity is compared against this set, never by looking for
    the name inside a sentence. A real page says «بسعر يبدأ من 110 ج.م.» and
    never says «نتفليكس», and a sentence that mentions the other product in
    passing is not a price for it.
    """
    names: set[str] = set()
    for token in sourcing.tokens(text or ""):
        name = canonical_product(token)
        if name in PRODUCT_ALIASES:
            names.add(name)
    return names


# Words that follow a conjunction and look like names but are not: verb forms,
# pronouns and discourse markers. The bias is deliberate - a miss gives a
# silent one-sided answer, a phantom side invents a product he never asked
# about, and only one of those is visible to him.
NOT_A_NAME = frozenset(
    sourcing.normalise(word)
    for word in (
        "كمان", "بس", "بعدين", "بعد", "قبل", "برضو", "برضه", "تاني",
        "شاهدت", "جربت", "خلصت", "دفعت", "خدت", "عندي", "معايا", "ليا",
        "انا", "انت", "هو", "هي", "احنا", "ممكن", "عايز", "عاوز", "نفسي",
        "واحد", "احد", "حد", "حاجة", "ايوه", "تمام", "ماشي", "طيب", "اه",
    )
)


def joined_candidates(text: str | None) -> list[str]:
    """Names joined by a conjunction, whether or not the table knows them.

    The join is read structurally - a free «ولا» or «أو», or a «و» glued to
    the word - because detection that depends on both names resolving would
    turn every gap in the alias table into a silent one-sided answer.
    A glued candidate only counts inside a list: the token before it has to
    be a product or another candidate, which is what keeps «وشاهدت الفيلم» and
    «واحد صاحبي» from inventing a side.
    """
    tokens = sourcing.tokens(text or "")
    keys = [sourcing.normalise(token) for token in tokens]
    found: list[str] = []
    for index, key in enumerate(keys):
        candidate = ""
        if key in ("ولا", "أو", "او"):
            if index + 1 < len(tokens):
                candidate = tokens[index + 1]
        elif key.startswith("و") and len(key) > 3:
            rest = tokens[index][1:]
            if rest not in NOT_A_NAME and not sourcing.is_filler(rest):
                previous = keys[index - 1] if index else ""
                in_a_list = bool(identity_of(previous)) or previous in [
                    sourcing.normalise(name) for name in found
                ]
                if in_a_list:
                    candidate = rest
        if (
            candidate
            and sourcing.normalise(candidate) not in NOT_A_NAME
            and not sourcing.is_filler(candidate)
        ):
            if candidate not in found:
                found.append(candidate)
    return found


def not_a_name(token: str | None) -> bool:
    """A word the name detector has already ruled out as a name."""
    if not token:
        return True
    if sourcing.normalise(token) in NOT_A_NAME:
        return True
    return is_machinery_word(token)


def is_machinery_word(token: str) -> bool:
    """A word that joins or qualifies rather than naming something."""
    from app.brain import followup as him_followup  # local: the two would cycle

    return him_followup.is_machinery(token)


def period_of(text: str | None) -> str | None:
    """The period a sentence names, or None when it names none.

    A difference is only a difference when both sides are priced over the same
    span, and the span has to be stated.
    """
    return sourcing._period_named(text)


def products_asked(text: str | None) -> list[str]:
    """Every product the question itself names, in the order he wrote them.

    Two names in one question is a two-part question, and answering one part
    is half an answer: this is how the reply builder knows a side is missing.
    """
    found: list[str] = []
    for bare, glued in sourcing.product_spellings(text):
        # One normaliser for both readers of a question: the bare name comes
        # back resolved, and the glued spelling is only a spelling of it.
        name = canonical_product(bare) or (canonical_product(glued) if glued else None)
        if name in PRODUCT_ALIASES and name not in found:
            found.append(name)
    # A name joined to a product he did ask about is a side of the question
    # even when the alias table has never heard of it: detection cannot depend
    # on the table knowing both sides, or its gaps become the silent drop.
    known = set()
    for name in found:
        known |= identity_of(name)
    for candidate in joined_candidates(text):
        if candidate not in found and not (identity_of(candidate) & known):
            found.append(candidate)
    return found


def is_spending_question(question: str | None) -> bool:
    """Is he asking what he pays, rather than what the thing costs?"""
    profile = sourcing.question_profile(question)
    if profile.intent == "price":
        # «بكام» asks what it costs, whoever is paying.
        return False
    normalised = sourcing.normalise(question)
    if any(marker in normalised for marker in SPENDING_MARKERS):
        return True
    return person_marker(question)


def is_world_claim(claim: Claim, question: str | None) -> bool:
    """Is this a claim about the world, which his own words can never prove?"""
    if claim.claim_type == MONEY:
        # «بدفع كام في شاهد؟» is a question about his own spending, and only
        # he can answer it - and only with a sentence whose payer is him.
        # «شاهد بكام؟» is a question about the price.
        if not is_spending_question(question):
            return True
        return not person_marker(claim.sentence)
    if claim.claim_type == AVAILABILITY:
        return True
    if claim.subject_key:
        return True
    return not personal_marker(claim.sentence)


# The phrasings he actually uses to ask, beyond a bare question mark. The
# class rule is the main defence; this catches the personal version of the
# same trick, where his question would otherwise look like his statement.
_QUESTION_OPENERS = (
    "هل", "ايه", "إيه", "كام", "بكام", "فين", "امتى", "إمتى", "ينفع",
    "ممكن", "ليه", "ازاي", "إزاي", "مين", "قد ايه", "قد إيه",
)
_QUESTION_PHRASES = (
    "عايز اعرف", "عاوز اعرف", "عايزة اعرف", "نفسي اعرف", "نفسى اعرف",
    "محتاج اعرف", "محتاجه اعرف", "قولي", "قولى", "ولا لا", "ولا لأ",
    "صح", "محتاج اعرف سعر", "عايز اعرف سعر",
)


def _is_question(text: str) -> bool:
    """Is this sentence asking something rather than stating it?"""
    body = (text or "").strip()
    if not body:
        return True
    if "؟" in body or body.endswith("?"):
        return True
    normalised = sourcing.normalise(body)
    padded = f" {normalised} "
    words = normalised.split()
    if words and any(words[0] == opener for opener in _QUESTION_OPENERS):
        return True
    if any(f" {opener} " in padded for opener in _QUESTION_OPENERS):
        return True
    return any(f" {phrase} " in padded for phrase in _QUESTION_PHRASES)


def _figures_match(claim: Claim, text: str) -> bool:
    figures = grounding.numbers_in(claim.sentence)
    return bool(figures) and figures <= grounding.numbers_in(text)


# Nouns that name "the thing" or an attribute of it and never a product.
# A question built only from these names nothing, so a sentence that repeats
# them has named nothing either.
_VAGUE_NOUNS = {
    "منصه", "منصات", "موقع", "مواقع", "تطبيق", "تطبيقات", "ابلكيشن",
    "برنامج", "شبكه", "منتج", "خدمات", "قناه", "قنوات", "باقه", "باقات",
    "خدمه",
}


def _vague_subjects(question: str | None) -> set[str]:
    """The vague nouns a question names, when it names no product at all."""
    return {
        canonical_product(token)
        for token in sourcing.tokens(question or "")
        if token in _VAGUE_NOUNS
    }


def _page_subject(page_product: str | None) -> set[str] | None:
    """The products a page is about, read off the words its context names.

    The context the search layer hands us is the alias join - «نتفليكس
    netflix» - not a single key, so the whole string is never in the alias
    map. Judged whole, every publisher's own page would be refused and the
    price he used to get would come back as the honest line. It is judged by
    its tokens instead: any one of them naming the subject is enough.
    """
    if not page_product:
        return None
    return {
        canonical_product(token) for token in sourcing.tokens(page_product)
    }


# A plan is not a product: publishers price by tier, so «باقة VIP 199 جنيه» is
# the ordinary shape of a price sentence and VIP says which plan, not which
# service.
# «دو» is not here: it is Du, the telecom brand, and it spells the plan "duo"
# only in the Latin form. Stripping the Arabic word as a tier made a Du claim
# impossible to source even from Du's own page.
_TIER_WORDS = {
    sourcing._bare(sourcing.normalise(marker))
    for markers in sourcing.TIER_MARKERS.values()
    for marker in markers
} | {"vip"}


# «العائله» is how the normaliser spells «العائلة», and the proclitic «لـ» is
# glued in front of it («للعائلة»), so the marker has to be matched on the
# normalised form with the prefix stripped. Without that the plan rule reads
# every family price as a plain one and never fires.
_PLAN_MARKERS = ("عايله", "عائلة", "family", "فردي")


def _plan_of(words) -> str | None:
    """Which plan a stretch of words names: the family plan, or the plain one."""
    for word in words:
        key = sourcing.normalise(word)
        stripped = key[1:] if key.startswith("ل") else key
        if any(marker in stripped for marker in _PLAN_MARKERS):
            return "family"
    return None


def _joined_form(word: str) -> bool:
    """Is this a spelling that only resolves once its conjunction is removed?"""
    key = sourcing.normalise(word).replace(" ", "").lower()
    return any(
        len(key) > len(prefix)
        and key.startswith(prefix)
        and _ALIAS_INDEX.get(key[len(prefix):]) is not None
        for prefix in _CONJUNCTION_PREFIXES
    )


def _sits_like_a_brand(words, position: int) -> bool:
    """Does this word sit where a price tag sits, with a figure after it?

    «وشاهد بـ79 جنيه» is Shahid; «وشاهد القنوات» is the verb "and watch the
    channels". Nothing but the company it keeps tells them apart, and the
    company a brand keeps is a figure.
    """
    return any(sourcing.has_digit(word) for word in words[position + 1:])


def _names_here(words) -> list[tuple[int, str | None]]:
    """The names in a clause, in order, with the excluded spellings marked.

    A product is a product. «وشاهد» and «وتود» are excluded from the join, so
    they are not the product; they still count as a name *being written* where
    they sit like a brand, which is what makes «أنغامي بـ49 وشاهد بـ79» a
    two-name clause. Where the same spelling is the verb («وشاهد القنوات») it
    is not a name at all and the clause keeps its single product.
    """
    names: list[tuple[int, str | None]] = []
    for position, word in enumerate(words):
        product = canonical_product(word)
        if product in PRODUCT_ALIASES:
            names.append((position, product))
        elif _joined_form(word) and _sits_like_a_brand(words, position):
            names.append((position, None))
    return names


def _owns(product: str | None) -> tuple[str, str | None]:
    return ("owned", product) if product else ("unowned", None)


def _figure_owner_first(
    text: str | None, figure: str | None
) -> tuple[str, str | None]:
    """Whose figure is this? ("owned", product) / ("unowned", None) / ("nameless", None).

    The ruled lines, in the order they apply:

    1. A clause naming exactly one product owns every figure in it.
    2. Several names before a figure with none of them holding a figure of its
       own between it and the next name: ambiguous, the figure belongs to
       nobody, every claim on it refuses.
    3. Otherwise the nearest preceding name owns it, and a claim about another
       product refuses.
    4. A joined homograph that no figure follows names nothing, so it is not a
       name for any of the above.

    Two shapes are ambiguous whatever the nearest name says, because the
    pairing is scrambled rather than nearest: prices written before any name
    («49 جنيه لاشتراك أنغامي و79 جنيه لاشتراك شاهد»), and a clause that puts
    every name before every figure («اشتراك شاهد وأنغامي 49 جنيه و79 جنيه» -
    nearest-name would hand Anghami Shahid's 49).

    Line seven lives here too: a figure whose clause names nothing belongs to
    nobody - except in the price-list shape, where the clause before it names
    exactly one product and this clause is nothing but a figure, its currency
    and a period («اشتراك أنغامي: 49 جنيه»).
    """
    if not text or not figure:
        return ("nameless", None)
    wanted = sourcing.normalise(str(figure)).strip()
    for sentence in _SENTENCE_BREAK.split(sourcing.normalise(text)):
        clauses = _CLAUSE_BREAK.split(sentence)
        names_by_clause = [_names_here(sourcing.tokens(clause)) for clause in clauses]
        if not any(names_by_clause):
            continue
        for index, clause in enumerate(clauses):
            words = sourcing.tokens(clause)
            position = next(
                (i for i, word in enumerate(words) if wanted in word), None
            )
            if position is None:
                continue
            names = names_by_clause[index]
            if not names:
                # Line seven, with the price-list shape as its one exception.
                if (
                    index > 0
                    and len(names_by_clause[index - 1]) == 1
                    and _only_a_figure_and_its_noun(clause)
                ):
                    return _owns(names_by_clause[index - 1][0][1])
                return ("unowned", None)
            if len(names) == 1:
                return _owns(names[0][1])
            figures = [i for i, word in enumerate(words) if sourcing.has_digit(word)]
            if figures and figures[0] < names[0][0]:
                return ("unowned", None)
            if figures and names[-1][0] < figures[0]:
                return ("unowned", None)
            before = [name for name in names if name[0] < position]
            if not before:
                return ("unowned", None)
            if len(before) == 1:
                return _owns(before[0][1])
            if any(
                not any(sourcing.has_digit(word) for word in words[i + 1:position])
                for i, _ in before[:-1]
            ):
                return ("unowned", None)
            return _owns(before[-1][1])
    return ("nameless", None)


def _figure_owner(
    text: str | None, figure: str | None, subject: str | None = None
) -> tuple[str, str | None]:
    """Whose figure is this, for the claim's own product?

    A figure can be stated once per product: «شاهد 49 جنيه، أنغامي 49 جنيه في
    الشهر» prices each of them, and reading only the first occurrence hands
    the claim Anghami's price owned by Shahid. So each occurrence is read on
    its own and the claim holds when one of them is the subject's own figure.
    Without a subject this is exactly the ruled reading.
    """
    first = _figure_owner_first(text, figure)
    wanted = canonical_product(subject) if subject else None
    if not wanted or (first[0] == "owned" and first[1] == wanted):
        return first
    needle = sourcing.normalise(str(figure or "")).strip()
    for clause in _CLAUSE_BREAK.split(sourcing.normalise(text or "")):
        words = sourcing.tokens(clause)
        if not any(needle in word for word in words):
            continue
        verdict = _figure_owner_first(clause, figure)
        if verdict[0] == "owned" and verdict[1] == wanted:
            return verdict
    return first


def _figure_plan(
    text: str | None, figure: str | None, subject: str | None = None
) -> str | None:
    """The plan the figure is priced for, read from its own name to its figure.

    A figure stated once per product carries a plan once per product, so every
    occurrence is read and the claim's own product picks the one that speaks
    for it.
    """
    if not text or not figure:
        return None
    wanted = sourcing.normalise(str(figure)).strip()
    wanted_subject = canonical_product(subject) if subject else None
    found: list[tuple[tuple[str | None, ...], str | None]] = []

    def _starts_another_price(word: str) -> bool:
        key = sourcing.normalise(word)
        return (
            sourcing.has_digit(word)
            or canonical_product(word) in PRODUCT_ALIASES
            or "سعر" in key
        )

    for sentence in _SENTENCE_BREAK.split(sourcing.normalise(text)):
        clauses = _CLAUSE_BREAK.split(sentence)
        names_by_clause = [_names_here(sourcing.tokens(clause)) for clause in clauses]
        for index, clause in enumerate(clauses):
            words = sourcing.tokens(clause)
            positions = [i for i, word in enumerate(words) if wanted in word]
            if not positions:
                continue
            names = names_by_clause[index]
            for position in positions:
                forward_end = next(
                    (
                        i
                        for i in range(position + 1, len(words))
                        if _starts_another_price(words[i])
                    ),
                    len(words),
                )
                backward = None
                before = [name for name in names if name[0] < position]
                if before:
                    backward = _plan_of(words[before[-1][0]:position])
                elif names:
                    backward = _plan_of(words[:position])
                elif index > 0 and len(names_by_clause[index - 1]) == 1:
                    previous = sourcing.tokens(clauses[index - 1])
                    backward = _plan_of(
                        previous[names_by_clause[index - 1][0][0]:]
                    )
                found.append(
                    (
                        tuple(product for _, product in names),
                        backward or _plan_of(words[position:forward_end]),
                    )
                )
    if not found:
        return None
    if wanted_subject:
        for products, plan in found:
            if products == (wanted_subject,) and plan:
                return plan
    return found[0][1]


def _only_a_figure_and_its_noun(clause: str) -> bool:
    """Is this clause nothing but a price - a figure, its currency and a period?

    «49 جنيه في الشهر» is. «49 جنيه و79 جنيه» is not: two figures and a
    conjunction. «وبيزيد 10 جنيه للعائلة» is not: a verb is doing work in it.
    This is what makes the colon and the comma transparent in the price-list
    shape («اشتراك أنغامي: 49 جنيه في الشهر») without reopening the list.
    """
    allowed = (
        {sourcing.normalise(word) for word in sourcing._CURRENCY_UNITS}
        | {sourcing.normalise(word) for word in sourcing._PERIOD_UNITS}
        | {sourcing.normalise(word) for word in sourcing._PRICE_NOUNS}
        | {"في", "كل", "فقط", "الشهر", "السنه", "جنيه"}
    )
    words = [
        sourcing.normalise(word)
        for word in sourcing.tokens(clause)
        if not sourcing.has_digit(word)
    ]
    return all(word in allowed for word in words)


def _figure_in_a_nameless_clause(text: str | None, figure: str | None) -> bool:
    """Line seven: a figure whose clause names no product belongs to nobody.

    «شاهد وأنغامي: 49 جنيه و79 جنيه» names both products in one clause and
    prices them in the next, which names neither. Carrying the last name
    across the comma is the tempting fix and the wrong one: it hands Anghami
    the 79, because Anghami is the name nearest the comma, and every wrong
    figure survives. A figure that sits in a clause with no name in it is
    nobody's, so every claim on it refuses.

    The sentence-level exemption is untouched: when no clause of the sentence
    names a product, this says nothing and the official page still answers.
    """
    if not text or not figure:
        return False
    wanted = sourcing.normalise(str(figure)).strip()
    for sentence in _SENTENCE_BREAK.split(sourcing.normalise(text)):
        clauses = _CLAUSE_BREAK.split(sentence)
        figure_clause_names: bool | None = None
        named_here = False
        previous_names = 0
        for clause in clauses:
            words = sourcing.tokens(clause)
            names_here = [
                word
                for word in words
                if canonical_product(word) in PRODUCT_ALIASES
            ]
            has_name = bool(names_here)
            named_here = named_here or has_name
            if figure_clause_names is None and any(wanted in w for w in words):
                figure_clause_names = has_name
                # The colon and the comma are transparent in the price-list
                # shape: when the clause before this one names exactly one
                # product and this clause is nothing but a figure, its
                # currency and a period, the figure is that product's. «منتج:
                # السعر» is how a price list is written, and refusing it is
                # the rule eating its own purpose.
                if (
                    not has_name
                    and previous_names == 1
                    and _only_a_figure_and_its_noun(clause)
                ):
                    return False
            previous_names = len(names_here)
        if figure_clause_names is None:
            continue
        # The rule is about the clause the figure sits in, and it stops at the
        # sentence: a name in the sentence before («نتفليكس رفعت سعرها. الاشتراك
        # الشهري 49 جنيه») is a name the writer has already given, not one the
        # figure is borrowing across a list.
        return named_here and not figure_clause_names
    return False


def _names_a_product(text: str) -> bool:
    """Does this sentence name a product, rather than a plan or an attribute?"""
    return bool(entity_tokens(text) - _TIER_WORDS)


def _is_generic_subject(token: str | None) -> bool:
    """Is this word a stand-in for the thing rather than the thing itself?"""
    if not token:
        return False
    return token in sourcing._GENERIC


# A name this short is a word before it is a brand: «وي» is the connective
# "and", «تود» is the verb "you wish", «دو» is the telecom brand Du. Matching
# them as a bag of tokens let a sentence that mentions Shahid and Netflix carry
# a WE or TOD price, because the connective happened to spell a brand. The line
# sits at four characters: at three, «تود» is still the verb in most sentences
# he would read, and the same mistake comes back by one more letter.
_SHORT_NAME_CHARS = 4

_SENTENCE_BREAK = re.compile(r"[.!?\u061f\n]+")
_CLAUSE_BREAK = re.compile(r"[.،,؛;:!?؟\n]+")
_LATIN_TOKEN = re.compile(r"[0-9a-z]+")


_BARE_CONJUNCTIONS = {"و", "او", "ف"}

# The words that say how a sentence is asked or what a plan is, rather than
# naming something. A conjunction that follows one of these joins a question
# or a plan, not two products.
_NOT_A_NAME = set(sourcing._GENERIC) | _TIER_WORDS | _VAGUE_NOUNS | _FUNCTION_WORDS


def _second_item_in_a_list(words: list[str], position: int) -> bool:
    """«دو و وي»: the short name is the second item of a list.

    The word in front of it is a bare conjunction and the word in front of
    that is an ordinary word rather than a question word or a plan word, so a
    list is being written and the short name is its second item. The tables do
    not have to know what the first item is: «دو» is Du and in no table, and
    the point is that the short name behind it is a name in a list either way.
    Only ever blocks. A short name that is not behind a conjunction is
    untouched, which is the ordinary «اشتراك وي 49 جنيه».
    """
    if position < 2 or words[position - 1] not in _BARE_CONJUNCTIONS:
        return False
    return words[position - 2] not in _NOT_A_NAME


def _beside(words: list[str], position: int) -> list[str]:
    """The words either side of a token, looking past a bare conjunction.

    «اشتراك شاهد و وي 49» puts the «و» between the two names, so the word
    beside «وي» is a conjunction that names nothing. Looking past it finds the
    product that makes the list a list.
    """
    before = position - 1
    while before >= 0 and words[before] in _BARE_CONJUNCTIONS:
        before -= 1
    after = position + 1
    while after < len(words) and words[after] in _BARE_CONJUNCTIONS:
        after += 1
    found: list[str] = []
    if before >= 0:
        found.append(words[before])
    if after < len(words):
        found.append(words[after])
    return found


def _names_the_product(text: str, token: str) -> bool:
    """Does the sentence name the product, or only share its letters?

    A long name is a name wherever it appears. A short one is a word too, so
    it names the product only where a brand actually sits: in the Latin
    spelling, which no Arabic sentence collides with, or in the same clause as
    the figure and a word that says money or a plan. «اشتراك وي 49 جنيه في
    الشهر» names WE; «شاهد وي نتفليكس 49 جنيه في الشهر» says "and".
    """
    wanted = canonical_product(token)
    if wanted is None:
        return False
    # A long name is a name wherever it appears - except in a joined spelling
    # that is really a verb, which is the one case where length says nothing:
    # «وتود تعرف الأسعار» is four characters and still the verb "you wish".
    # The line is measured on the canonical form, not the raw token: «وتود» is
    # four characters and its canonical «تود» is three, so the raw count let a
    # short name clear a line that exists to catch short names.
    canonical = canonical_product(token) or token
    long_name = (
        len(canonical) >= _SHORT_NAME_CHARS
        # The Latin spelling is a name wherever it appears, which is the whole
        # reason the short-name guard exists: no Arabic sentence collides with
        # «WE» or «TOD». Measured on the token as well as the canonical form,
        # because a short Arabic canonical («وي», «تود») would otherwise send
        # a Latin spelling down the Arabic collision guard and lose the name.
        or bool(_LATIN_TOKEN.fullmatch(canonical))
        or bool(_LATIN_TOKEN.fullmatch(sourcing.normalise(token)))
    )
    for clause in _CLAUSE_BREAK.split(sourcing.normalise(text)):
        words = sourcing.tokens(clause)
        for position, word in enumerate(words):
            # The same name in another spelling is still the name: the caller
            # may hold «تود» while the sentence spells it «وتود», and comparing
            # raw words would miss that occurrence and skip the guard below.
            if word != token and canonical_product(word) != wanted:
                continue
            # A joined spelling that is really a verb does not name a product:
            # «فشاهد الأسعار على الموقع» is "so watch the prices on the site".
            # A brand sits beside its figure, so a joined spelling with no
            # figure after it is read as the verb. Refusing a real name here
            # costs an answer; accepting a verb costs a figure.
            if long_name:
                return True
            if not (
                sourcing.has_digit(clause) and sourcing.has_price_noun(clause)
            ):
                continue
            # A short name wedged between product names is the connective, not
            # a brand: «اشتراك شاهد وي نتفليكس 49» is "Shahid and Netflix",
            # and the price noun in the clause must not be enough to save it.
            # In «اشتراك وي 49 جنيه» the neighbours are a plan word and the
            # figure, which is where a brand actually sits.
            beside = _beside(words, position)
            if any(
                canonical_product(neighbour) in PRODUCT_ALIASES
                for neighbour in beside
            ):
                continue
            if _second_item_in_a_list(words, position):
                continue
            return True
    return False


def _products_named(text: str, required: set[str]) -> set[str]:
    """The products a sentence names, with short names judged where they sit."""
    present: set[str] = set()
    for token in sourcing.tokens(text):
        product = canonical_product(token)
        if product in required and not _names_the_product(text, token):
            continue
        present.add(product)
    return present


# A question that puts two things against each other names both, and a page
# for one of them is not an answer to it. The openers are a different family:
# «فين أرخص اشتراك شاهد؟» compares prices, not products, and carries none of
# these markers.
_COMPARISON_MARKERS = (
    "ولا", "او", "مش", "زي", "اغلي من", "ارخص من", "احسن من",
)

# What such a question uses to ask rather than to name. Without this the marker
# itself would become a required name and every comparison question would
# refuse for the wrong reason.
_COMPARISON_FILLER = {
    "ولا", "او", "مش", "زي", "اغلي", "ارخص", "احسن", "من", "فين",
    "مين", "لم", "لن", "مع", "هم", "ترى", "اذا", "ازا", "حتى", "غير",
    "عند", "لحد", "دول", "انت", "احنا", "ايه", "كام", "بكام", "قد",
    "بل", "ثم", "كل", "اي", "ان", "ما", "لا", "يا",
    # Pointing words stand for a thing rather than naming it: «شاهد أرخص من
    # كده؟» compares Shahid with "that", not with a second product, and
    # demanding «كده» inside the source sentence refused a question that used
    # to answer.
    "كده", "كدا", "غيره", "غيرها", "ده", "دي", "دا",
    # The verbs and pointing words that sit right after «مش» in ordinary
    # speech: «مش عارف بكام شاهد؟» is one product and a verb, not a comparison.
    # «عايز» and «محتاج» are already handled by the person-verb filter.
    "عارف", "فاهم", "متاكد", "انهي",
} | _TIER_WORDS


def _names_in(question: str | None) -> set[str]:
    """The names a question carries, with the asking words taken out."""
    return {
        token for token in entity_tokens(question)
        if token not in _COMPARISON_FILLER
    }


def _carries_a_marker(question: str | None) -> bool:
    """Does the question carry any disjunction or comparison marker?"""
    return any(
        sourcing.has_marker(question, marker) for marker in _COMPARISON_MARKERS
    )


def _compares_two_things(question: str | None) -> bool:
    """Does the question put two things against each other?

    A marker on its own is not a comparison. «مش عارف بكام شاهد؟» is one
    product with a verb in front of the marker, and reading it as a comparison
    demanded «عارف» inside the source sentence, which refused a question that
    used to answer. So the marker has to sit between two names: one before it
    and one after it.
    """
    words = sourcing.tokens(question or "")
    named = _names_in(question)
    if not named:
        return False
    for marker in _COMPARISON_MARKERS:
        parts = sourcing.tokens(marker)
        if not parts:
            continue
        for start in range(len(words) - len(parts) + 1):
            if words[start:start + len(parts)] != parts:
                continue
            before = any(word in named for word in words[:start])
            after = any(word in named for word in words[start + len(parts):])
            if before and after:
                return True
    return False


def _product_gate(
    claim: Claim,
    text: str,
    question: str | None,
    *,
    web: bool = False,
    official: bool = False,
    page_product: str = "",
) -> bool:
    """Does this sentence carry the subject the claim is about?

    One rule: the sentence has to contain the claim's subject, in any spelling
    the alias table joins. On the web route the question's subject counts too,
    because a reply that has wandered to another product has not answered him:
    a Netflix price is not an answer about Shahid however money-shaped it is.
    A sentence that carries neither subject counts only from the subject's own
    page, and only when it names no product of its own - a listicle's bullet
    cannot borrow its title's product.

    His own words are judged without the question's subject: a reminder about
    his study time is not about a product at all, and demanding that his own
    sentence repeat a verb from his question would lose the answer. Money is
    still tested against the claim's own subject there, which is what keeps
    «بدفع 49 جنيه في نتفليكس» out of a Shahid payment.

    Two more rules keep the words from standing in for the thing. A generic
    subject - «المنصة», «الموقع» - is not a product: a sentence that repeats
    the word has named nothing, so it has to name a product of its own before
    it can carry the claim. And a page's authority belongs to the product that
    page is about: the exemption for a sentence that names no product applies
    only when the page itself is the subject's own page.
    """
    # Ownership, before anything else: the figure has to be the subject's,
    # by the ruled lines, and it has to be priced for the plan the claim
    # asserts. A figure in a clause that names nothing belongs to nobody.
    if claim.figure:
        kind, owner = _figure_owner(text, claim.figure, claim.subject_key)
        if kind == "unowned":
            return False
        if kind == "owned" and claim.subject_key:
            subject = canonical_product(claim.subject_key)
            if subject and owner != subject:
                return False
        if claim.claim_type == MONEY and _plan_of(
            sourcing.tokens(claim.sentence)
        ) != _plan_of((_figure_plan(text, claim.figure) or "").split()):
            return False
    required: set[str] = set()
    generic = False
    if claim.subject_key:
        token = canonical_product(claim.subject_key)
        required.add(token)
        generic = generic or _is_generic_subject(token)
    if web:
        # The inverted default, wherever a marker appears: a name the tables do
        # not know refuses the question instead of letting one page answer it.
        # «مش شاهد، ديزر بكام؟» names Deezer, and no source sentence can carry
        # a name the tables cannot read, so the honest outcome is a refusal.
        if _carries_a_marker(question) and any(
            canonical_product(product) not in PRODUCT_ALIASES
            for product in _names_in(question)
        ):
            return False
        if _compares_two_things(question):
            # «ديزر ولا شاهد؟» names two things, and the second name need not
            # be one the tables know: a page for the first is still not an
            # answer to it. Every name the question carries is required here,
            # without the alias filter, and the words it uses to ask - the
            # marker itself, the comparatives, the plan words - are not names.
            # This can only ever refuse more: it adds to the required set and
            # never to the sources. A question that names one thing and
            # compares prices rather than products («فين أرخص اشتراك شاهد؟»)
            # carries no marker and is untouched.
            named = {
                canonical_product(token)
                for token in entity_tokens(question)
                if token not in _COMPARISON_FILLER
            }
            # The inverted default: after a marker, a name the tables do not
            # know refuses the question instead of letting one page answer it.
            # A missing word then costs a visible refusal rather than a wrong
            # figure, and the next day's word list closes it.
            if any(product not in PRODUCT_ALIASES for product in named):
                return False
        else:
            # Every product the question names is required, not just the first
            # one the alias table happens to prefer. «أنغامي ولا شاهد؟» asks
            # about two things, and a page for either of them is not an answer
            # to it: the sentence has to carry both, which a one-product page
            # cannot do. A question naming no known product keeps the old
            # single-entity rule, so an unknown brand still has a subject to
            # match.
            named = {
                canonical_product(token)
                for token in entity_tokens(question)
                if canonical_product(token) in PRODUCT_ALIASES
            }
        if not named:
            entity = question_entity(question)
            if entity:
                named = {canonical_product(entity)}
        for product in named:
            required.add(product)
            generic = generic or _is_generic_subject(product)
    if not required and web:
        # The question named a thing only by a word every page on the topic
        # uses. That word is the subject, and the sentence still has to name a
        # product before it can carry the claim.
        vague = _vague_subjects(question)
        if vague:
            required |= vague
            generic = True
    if not required:
        return True
    present = _products_named(text, required)
    names_a_product = _names_a_product(text)
    if required <= present:
        if not generic:
            return True
        # The sentence repeated the word the question used and nothing more.
        # «المنصة فيها 40 قناة.» answers nothing until it says which platform.
        if names_a_product:
            return True
    if official and not names_a_product:
        # The page can only carry a claim about its own product. Two tests,
        # because a page can be wrong in two directions: the claim must not
        # name a product other than the subject - «أنغامي» is a claim about
        # Anghami whatever page it sits next to - and the page, when its
        # product is known, has to be the subject's own page. A page whose
        # product is unknown cannot be checked, so it is trusted only for a
        # claim that names no other product.
        named = {
            canonical_product(token) for token in entity_tokens(claim.sentence)
        }
        if not (named - required):
            page = _page_subject(page_product)
            if page is None:
                return True
            # The page has to be the subject's page and nothing else's, so the
            # test is equality and not intersection: a context naming two
            # services («شاهد نتفليكس») must not carry a claim about either.
            # Equality costs nothing because the subject is always one product
            # - _subject_key only ever returns the question's entity - and it
            # refuses the one multi-name case that exists, which is the vague
            # branch, where refusing is the right answer anyway.
            if len(page) == 1 and page == required:
                return True
    return False


def _attribute_matches(
    claim: Claim,
    text: str,
    question: str | None,
    world: bool,
    *,
    web: bool = False,
    official: bool = False,
    page_product: str = "",
) -> bool:
    """Does this sentence state the same kind of thing the claim states?

    A price needs a price sentence in the local currency, a date needs a date,
    a count needs the count, availability needs an availability word, and a
    world claim needs the entity in the sentence as well as the figure.
    """
    normalised = sourcing.normalise(text)
    if world and web and personal_marker(text):
        # A sentence about his own life is not evidence about the world, even
        # when a search engine returned it. His own words are about him by
        # definition, so this test is for the web route only.
        return False
    if not _product_gate(
        claim, text, question, web=web, official=official,
        page_product=page_product,
    ):
        return False
    # A source the gate accepted already matched the product over the page's
    # title and context, which is stricter than this sentence alone; asking
    # the sentence to repeat the name would drop real prices whose page says
    # the product in its title. The routes the gate never sees - his words and
    # a reused quote - do get the subject test.
    expected = claim.subject_key or question_entity(question)
    wanted = canonical_product(expected) if expected else None
    subject_ok = (not world) or web or (
        wanted is not None
        and any(
            canonical_product(token) == wanted
            for token in sourcing.tokens(text)
        )
    )
    if claim.claim_type == MONEY:
        if not (
            sourcing.is_money_sentence(text)
            and _figures_match(claim, text)
            and subject_ok
        ):
            return False
        if not world and not person_marker(text):
            # A personal money claim needs his own spending sentence, not a
            # price he read somewhere.
            return False
        if web:
            # The gate already judged the currency of an accepted source: a
            # question that named its market may be answered in another
            # currency, and re-testing it here would drop real prices.
            return True
        return sourcing.is_local_currency(
            sourcing.question_profile(question).locale, text
        )
    if claim.claim_type == COUNT:
        return _figures_match(claim, text) and subject_ok
    if claim.claim_type == DATE:
        return (
            _figures_match(claim, text)
            and _states_date(normalised)
            and subject_ok
        )
    if claim.claim_type == AVAILABILITY:
        return (
            any(marker in normalised for marker in AVAILABILITY_MARKERS)
            and subject_ok
        )
    return _carries_subject(claim, text)


def _coerce(item: Any) -> Evidence:
    if isinstance(item, Evidence):
        return item
    # A bare string is something he said or the app remembers of his.
    return Evidence(text=str(item or ""), kind=HIS_WORDS)


def spans_for(
    claim: Claim,
    accepted: Sequence[Any],
    question: str | None,
    evidence: Sequence[Any] = (),
) -> list[SupportSpan]:
    """The sentences that carry this claim, best first.

    Web sentences come from the sources the gate already accepted for this
    question, so a snippet it refused can never be evidence here. His own
    words may prove a personal claim and nothing else: a price, an
    availability statement or anything about a product is the world's
    business and needs a source. Our own earlier replies are admitted to
    nothing; when an earlier turn had a real span, that span comes back as a
    web sentence and has to clear the same attribute check as any other.
    """
    world = is_world_claim(claim, question)
    spans: list[SupportSpan] = []

    if accepted:
        allowed = sourcing.allowed_sources(question, accepted)
        matched = [
            source
            for source in allowed
            if _attribute_matches(
                claim,
                source.sentence,
                question,
                world,
                web=True,
                official=bool(getattr(source, "official", False)),
                page_product=str(getattr(source, "page_product", "") or ""),
            )
        ]
        for source in sourcing.rank(matched):
            spans.append(
                SupportSpan(
                    sentence=source.sentence,
                    kind="web",
                    url=source.url,
                    domain=source.domain,
                )
            )
    if spans:
        return spans

    for item in evidence:
        entry = _coerce(item)
        text = (entry.text or "").strip()
        if not text or entry.kind == OUR_REPLY:
            continue
        if entry.kind == HIS_WORDS:
            if world or _is_question(text):
                continue
            kind = "context"
        else:
            kind = "span" if entry.url else "web"
        if not _attribute_matches(
            claim, text, question, world, web=bool(entry.url)
        ):
            continue
        return [SupportSpan(text[:400], kind, entry.url, entry.domain)]
    return []


def evaluate(
    reply: str | None,
    accepted: Sequence[Any] = (),
    question: str | None = None,
    evidence: Sequence[Any] = (),
) -> tuple[list[LedgerEntry], str, list[str]]:
    """Every claim in the reply, the text that may go out, and what was cut."""
    entries: list[LedgerEntry] = []
    kept: list[str] = []
    dropped: list[str] = []
    for sentence in split_sentences(reply):
        claim_type = classify(sentence, question)
        if claim_type is None:
            kept.append(sentence)
            continue
        claim = build_claim(sentence, claim_type, question)
        spans = tuple(spans_for(claim, accepted, question, evidence))
        entries.append(LedgerEntry(claim=claim, spans=spans))
        if spans:
            kept.append(sentence)
        else:
            dropped.append(sentence)
    return entries, " ".join(kept), dropped


async def record(
    session: Any,
    *,
    owner_id: UUID,
    turn_id: str | None,
    surface: str,
    entries: Sequence[LedgerEntry],
) -> None:
    for entry in entries:
        claim_id = (
            await session.execute(
                CLAIM_INSERT,
                {
                    "owner_id": owner_id,
                    "turn_id": turn_id,
                    "surface": surface,
                    "sentence": entry.claim.sentence,
                    "claim_type": entry.claim.claim_type,
                    "figure": entry.claim.figure,
                    "subject_key": entry.claim.subject_key,
                    "status": "sourced" if entry.sourced else "unsourced",
                },
            )
        ).scalar_one()
        for position, span in enumerate(entry.spans):
            quote = str(span.sentence or "")
            digest = hashlib.sha256(quote.encode("utf-8")).hexdigest()
            await session.execute(
                SPAN_INSERT,
                {
                    "claim_id": claim_id,
                    "position": position,
                    "source_kind": span.kind,
                    "url": span.url,
                    "domain": span.domain,
                    "quote": quote,
                    "quote_hash": digest,
                    "evidence_hash": digest,
                },
            )


def _close_conjunction(text: str) -> str:
    """A kept sentence must not open with the conjunction of a dropped one."""
    body = (text or "").strip()
    if len(body) > 2 and body.startswith("و"):
        body = body[1:].lstrip(" ،,")
    return body


def _answers_the_question(text: str, question: str | None) -> bool:
    """Does what survived still answer the question he asked?

    A price question needs a price sentence to survive, not merely one that
    mentions the same product: «شاهد فيه أفلام حلوة.» is not the price of
    Shahid.
    """
    profile = sourcing.question_profile(question)
    if profile.intent == "price":
        if not sourcing.is_money_sentence(text):
            return False
        # A survivor that names a product has to name the right one: a
        # Netflix price is not an answer about Shahid, however money-shaped.
        expected = {
            canonical_product(token)
            for token in sourcing.question_profile(question).product_tokens
        }
        expected.discard(None)
        named = {
            canonical_product(token)
            for token in sourcing.question_profile(text).product_tokens
        }
        named.discard(None)
        if expected and named and not (named & expected):
            return False
        return True
    if profile.intent == "count":
        # What survived the ledger may be his own words: «بدفع 49 جنيه في
        # الشهر» answers «كام» about what he pays. The gate is where a price
        # is kept from answering a count, so here any figure is enough.
        # A count question is answered by a count, not by any figure. «الاشتراك
        # مية وعشرين في الشهر» is a price, and it must not answer «عندي كام
        # قناة؟»; «الباقة فيها مية وعشرين قناة» still does.
        return bool(_DIGITS.search(text or "")) or sourcing.carries_the_number_type(
            "count", text
        )
    if profile.intent == "date":
        return sourcing.carries_the_number_type("date", text)
    expected = question_entity(question)
    if expected is not None:
        return expected in sourcing.tokens(text)
    return bool((text or "").strip())


async def recent_spans(
    session: Any, *, owner_id: UUID, limit: int = 50, days: int = 7
) -> list[Evidence]:
    """Spans this owner's earlier turns earned, ready to be reused as web.

    Our own sentences are never evidence, but a sentence a real source said
    once does not stop being true because we quoted it earlier. It comes back
    here as a web sentence and has to clear the same checks as any other.
    """
    rows = (
        await session.execute(
            text(
                "SELECT s.quote, s.url, s.domain FROM public.kemet_claim_spans s"
                " JOIN public.kemet_claims c ON c.id = s.claim_id"
                " WHERE c.owner_id = :o"
                " AND s.source_kind IN ('web', 'span')"
                " AND s.fetched_at > now() - (:days * interval '1 day')"
                " ORDER BY s.fetched_at DESC LIMIT :n"
            ),
            {"o": owner_id, "days": days, "n": limit},
        )
    ).all()
    return [
        Evidence(text=row[0] or "", kind=WEB, url=row[1], domain=row[2])
        for row in rows
    ]


# One short line, said once, at the end of an answer that is all general
# knowledge: a definition, a piece of advice, who did what. It is only ever
# added where the strict rule would have cut the whole answer (see
# _plain_general_answer), never to a figure, a price, a date or a product.
GENERAL_KNOWLEDGE_NOTE = "ده من معلوماتي العامة، مش من مصدر."


def _without_notes(text: str) -> str:
    """The text with every copy of the note taken out and the gaps closed."""
    cleaned = (text or "").replace(GENERAL_KNOWLEDGE_NOTE, "")
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r" *\n *", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def detach_general_note(reply: str) -> tuple[str, str | None]:
    """Take every copy of the note off a settled reply: (text, the labelled answer).

    The note is a label on an answer, never an answer. It can sit at the end
    (settle put it there), at the start, in the middle, or twice (the model
    wrote one itself), so all of them come off, wherever they are. Drafting
    detaches straight after settle, lets every later stage work on the bare
    answer, and puts the label back last with attach_general_note. A reply
    that was nothing but notes has no answer to label: it becomes the
    nothing-found line.
    """
    text = reply or ""
    if GENERAL_KNOWLEDGE_NOTE not in text:
        return reply, None
    bare = _without_notes(text)
    if not bare:
        return grounding.HONEST_UNCERTAIN, None
    return bare, bare


def _squash(text: str) -> str:
    """One space between words, so a cut's spacing never decides a match."""
    return " ".join((text or "").split())


def _pieces(text: str) -> list[str]:
    return [
        _squash(p)
        for p in re.split(r"(?<=[.!?؟۔])\s+|\n+", text or "")
        if p.strip()
    ]


def _still_the_answer(cleaned: str, bare: str) -> bool:
    """True when everything left is still part of the labelled answer."""
    whole = _squash(bare)
    if _squash(cleaned) in whole:
        return True
    return all(piece in whole for piece in _pieces(cleaned))


_TERMINAL = (".", "!", "?", "؟", "…", "。", "۔")


def _ends_a_sentence(text: str) -> bool:
    return (text or "").rstrip().rstrip("\"'»)”").endswith(_TERMINAL)


def _ends_mid_sentence(text: str) -> bool:
    """The text stops on a letter: the end of a sentence was taken off.

    A number, an emoji, a closing bracket or quote, or any punctuation is an
    ending in its own right, so none of them is a fragment.
    """
    last = (text or "").rstrip()[-1:]
    return last.isalpha()


def attach_general_note(reply: str, bare: str | None) -> str:
    """The last step before a reply goes out. One rule: the label follows the
    claim, and nothing at all is never an acceptable reply.

    Every copy of the note is removed first, so no stage in between can leave
    one behind. If what is left is empty, the reply is the nothing-found line
    (with or without a note ever having been there). If what is left is still
    part of the answer settle labelled, even after a later stage cut a
    sentence out of it, the label goes back, once. If that remainder is
    shorter than three words it is not an answer, so it is the nothing-found
    line too. Anything else is not the labelled answer any more and goes out
    without the label.
    """
    text = reply or ""
    cleaned = _without_notes(text) if GENERAL_KNOWLEDGE_NOTE in text else text.strip()
    if not cleaned:
        return grounding.HONEST_UNCERTAIN
    if bare and bare.strip() and _still_the_answer(cleaned, bare):
        if len(_squash(cleaned).split()) < 3:
            return grounding.HONEST_UNCERTAIN
        # A fragment: the labelled answer ends a sentence and what is left
        # stops on a letter, so a cut took the end off it. The last non-empty
        # line of what is left is the one judged, so a reply in several lines
        # is judged by its own last line. Only when the answer itself ends in
        # punctuation; many Arabic replies never do, and those are not judged
        # by this check.
        if _ends_a_sentence(bare) and _ends_mid_sentence(cleaned):
            return grounding.HONEST_UNCERTAIN
        return f"{cleaned.rstrip()} {GENERAL_KNOWLEDGE_NOTE}"
    return cleaned


_LATIN = re.compile(r"[A-Za-z]")
_ORGANISATION = re.compile(r"شركه|شركة|موقع|تطبيق|http|www\.", re.I)


def _general_claim(claim: Any) -> bool:
    """A named fact, or «ينفع» used as «is it possible», not «is it available».

    «ينفع اتعلم برمجة لوحدي؟» is answered «أيوه ينفع»: the word is an advice
    word there. Every other availability marker («متاح», «متوفر», «شغال»)
    keeps the strict rule, so «ينفع» next to one of them is still strict.
    """
    if claim.claim_type == NAMED_FACT:
        return True
    if claim.claim_type != AVAILABILITY:
        return False
    lowered = sourcing.normalise(claim.sentence)
    found = {marker for marker in AVAILABILITY_MARKERS if marker in lowered}
    return found == {"ينفع"}


def _plain_general_answer(
    question: str | None,
    reply: str,
    entries: Sequence[LedgerEntry],
) -> bool:
    """Is this an ordinary answer that states no figure and names no company?

    A price, a date, a count, a product, a number in the reply or a company
    stays under the strict rule. Anything on the boundary stays strict too:
    every test below has to pass, and one miss keeps the strict treatment.
    """
    if not question or not entries:
        return False
    if any(
        entry.sourced or not _general_claim(entry.claim) for entry in entries
    ):
        return False
    if sourcing.question_profile(question).intent in ("price", "count", "date"):
        return False
    for text_body in (question, reply):
        # The grammar reader below decides what a number word is; of the old
        # reader only the dual stays, because the grammar reader does not read
        # it. The old adjacency reader added where it should multiply («تلاتين
        # مليون مشترك» came out as 1000030) and so held the vaguer elided
        # form of the same sentence to a different rule.
        if sourcing.has_digit(text_body) or sourcing.dual_counts(text_body):
            return False
        # A figure written in number words that a student could act on (a
        # price or plan, a date or deadline, a grade, a page or lesson) keeps
        # the strict rule. A bare one («في تلات حاجات») is background and the
        # answer stands with the note.
        if any(
            figure.tier == number_words.HARD
            for figure in number_words.figures(text_body)
        ):
            return False
        if _LATIN.search(text_body) or _ORGANISATION.search(sourcing.normalise(text_body)):
            return False
    # A named product keeps the strict rule, with one narrow exception: a bare
    # count about it («نتفليكس عندها تلاتين مليون»), with no price, plan, date
    # or offer feature. A figure like that reads as general knowledge for any
    # company, so it is treated the same whether or not the alias table knows
    # the name. A product with no figure at all stays strict.
    if products_asked(question) or products_asked(reply):
        found = number_words.figures(reply)
        if not found or any(f.tier == number_words.HARD for f in found):
            return False
    return not sourcing.has_price_noun(reply)


async def settle(
    session: Any,
    *,
    owner_id: UUID,
    turn_id: str | None,
    surface: str,
    reply: str,
    accepted: Sequence[Any] = (),
    question: str | None = None,
    evidence: Sequence[Any] = (),
    general_ok: bool = False,
) -> str:
    """Record the reply's claims and return the text that may go out.

    `general_ok` is set by the caller when the question asks for nothing that
    lives outside the model: a joke, a word's meaning, a rule, a formula, a
    definition, advice. There the reply is labelled as general knowledge
    instead of being replaced with the no-source line, because that line is
    not an answer to any of them. A question about a price, a rate, a date, a
    count, a product or a news fact never sets it, so the strict rule still
    holds exactly where it was written for. (١٨ ديسمبر ٢٠٢٦ — حملة الأسئلة:
    ١٩ من ٢٠ فشل كانوا «دورت وملقيتش مصدر» على أسئلة عادية.)
    """
    entries, kept, dropped = evaluate(reply, accepted, question, evidence)
    if not entries:
        return reply
    general = bool(dropped) and (
        general_ok or _plain_general_answer(question, reply, entries)
    )
    try:
        await record(
            session,
            owner_id=owner_id,
            turn_id=turn_id,
            surface=surface,
            entries=entries,
        )
        # Committed here rather than left to the send: what the reply asserted
        # is worth keeping even when the delivery that follows fails.
        await session.commit()
    except Exception as exc:  # noqa: BLE001 - a record must never cost a reply
        _FAILURES["count"] += 1
        _FAILURES["last_error"] = type(exc).__name__
        logger.warning(
            "claim ledger write failed, reply kept unchanged: %s",
            type(exc).__name__,
        )
        try:
            await session.rollback()
        except Exception:  # noqa: BLE001 - the session may already be gone
            logger.warning("claim ledger rollback failed")
        return reply
    if general:
        # The label means one thing: nothing in this reply came from a source.
        # It does not say the sentence is safe, and it does not say company
        # facts are checked: the ledger cannot tell a company claim from any
        # other named fact without a list of names, and no such list is kept.
        # What stays strict is anything with a figure, a price, a count or a
        # date. The claims stay on the ledger as unsourced, which is what they
        # are. The line is said once: a reply that already ends with it, as
        # when the same reply is settled twice, is returned as it is.
        if reply.rstrip().endswith(GENERAL_KNOWLEDGE_NOTE):
            return reply
        return f"{reply.rstrip()} {GENERAL_KNOWLEDGE_NOTE}"
    if not dropped:
        if sourcing.question_profile(question).intent in ("price", "count", "date"):
            # Nothing was cut, and the answer still has to be an answer: a
            # sentence about the same product that states the wrong kind of
            # thing does not answer a price question.
            if not _answers_the_question(reply, question):
                return grounding.HONEST_UNCERTAIN
        return reply
    kept_text = _close_conjunction(kept)
    if kept_text and _answers_the_question(kept_text, question):
        return kept_text
    # What is left no longer answers the question he asked. Half an answer to
    # a different question is worse than saying the search came up empty.
    return grounding.HONEST_UNCERTAIN


REPEAT_MINIMUM = 2
REPEAT_WINDOW_DAYS = 30


@dataclass(frozen=True)
class RepeatClaim:
    """ادعاء اتكرر من غير دليل: نفس النص، وحالته `unsourced`."""

    sentence: str
    subject_key: str | None
    times: int

    def line(self) -> str:
        return f"«{self.sentence}» — اتقال {self.times} مرات من غير مصدر."


async def repeated_unsourced(
    session: Any, *, owner_id: UUID, limit: int = 10, days: int = REPEAT_WINDOW_DAYS
) -> list[RepeatClaim]:
    """الادعاءات اللي اتكررت من غير سند في آخر `days` يوم، الأكتر تكرارًا الأول."""
    rows = (
        await session.execute(
            text(
                "SELECT c.sentence, c.subject_key, count(*) AS times"
                " FROM public.kemet_claims c"
                " WHERE c.owner_id = :o AND c.status = 'unsourced'"
                " AND c.created_at > now() - (:days * interval '1 day')"
                " GROUP BY c.sentence, c.subject_key"
                " HAVING count(*) >= :minimum"
                " ORDER BY times DESC, c.sentence LIMIT :n"
            ),
            {"o": owner_id, "days": days, "minimum": REPEAT_MINIMUM, "n": limit},
        )
    ).all()
    return [RepeatClaim(sentence=row[0] or "", subject_key=row[1], times=int(row[2]))
            for row in rows]
