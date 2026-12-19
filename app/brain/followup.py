"""What a follow-up is asking about.

He writes in follow-ups. «بكام اشتراك أنغامي؟» and then «وكام للعائلة؟»: the
second message names no product, so the search layer searched the fragment
«كام للعائلة» and the gate had no subject to attach a figure to, and he got
the stall although the subject was one message back.

This module decides two things and nothing else:

  * which question is searched, and which subject the gate is told about;
  * whether the message is a follow-up at all, and whether a bare one has to
    be asked back rather than stalled.

It does not decide what an answer may say. The figure ownership rules and the
three-tier source rule are untouched: a resolved question whose sources do not
clear them still ends on the honest line, and a resolved question that names
one product can never carry another product's figure, because the composed
question names the product the gate matches on.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.brain import sourcing
from app.brain.claim_ledger import PRODUCT_ALIASES, canonical_product

# A follow-up is short. Longer than this and the message carries its own
# subject, whatever words it happens to share with the last turn.
MAX_FOLLOWUP_TOKENS = 6

# How far back the subject may be. Two of his own turns is a conversation;
# eight is a different conversation, and a bare «وكام؟» there has to ask which
# service rather than answer about something from the top of the window.
MAX_ANCHOR_TURNS = 2

# The words that open a continuation rather than a new question. They are
# listed whole, with the conjunction glued on, because Arabic glues «و» to the
# next word: «وكام» is one token.
CONTINUATIONS = frozenset(
    {
        "وكام", "وبكام", "وكم", "وكمان", "وكذلك", "وبعدين", "وطب", "وطيب",
        "ولو", "ونفس", "وازاي", "وليه", "وبعدها", "وبعدين",
        "كام", "بكام", "بكم", "سعر", "سعرها", "سعره", "أسعار", "اسعار",
        "طب", "طيب", "كمان", "و",
    }
)

# The intents a bare follow-up can be asked back about. A date or a time
# follow-up is left to the model: it can read the conversation, and asking him
# which service he means when he asked «امتى» would be noise.
ASK_INTENTS = ("price", "count")

# What he is asked when the subject is nowhere in the conversation. It names
# what is missing and what he can do about it, in his own dialect.
# Nouns that make the word after them a plan rather than a payment method.
_PLAN_NOUNS = frozenset(
    sourcing.normalise(word)
    for word in ("اشتراك", "باقة", "باقه", "عرض", "خدمة", "خدمه", "خط", "باندل")
)

# A condition is a grammatical position, not a vocabulary set: after one of
# these openers the clause cannot be the subject of a price question, so an
# unknown word there is not a brand.
CONDITION_OPENERS = frozenset(
    sourcing.normalise(word)
    for word in (
        "لو", "إذا", "اذا", "إن", "ان", "لما", "بحيث", "في حال", "لو كنت",
        "وانا", "وأنا", "و انا",
    )
)
# Inside a condition these are the frame, not the subject.
PAYING_VERBS = frozenset(
    sourcing.normalise(word)
    for word in (
        "دفعت", "دفعته", "دفعتها", "بدفع", "هدفع", "ادفع", "أدفع",
        "حولت", "بحول", "هستخدم", "استخدم", "خدته", "جددت", "جدد",
        "مشترك", "اشترك", "بشترك", "كنت",
    )
)
# The acts that are not the frame: taking it for a year, renewing, being
# subscribed already. They leave the condition parseable but change what is
# being asked, so the subject has to be confirmed instead of assumed.
CONDITION_ACTS = frozenset(
    sourcing.normalise(word)
    for word in ("خدته", "جددت", "جدد", "مشترك", "اشترك", "بشترك")
)
MONEY_MODIFIERS = frozenset(
    sourcing.normalise(word)
    for word in (
        "شامل", "غير شامل", "بالضريبة", "الضريبة", "ضريبة",
        "من غير الضريبة", "قبل الضريبة", "بعد الخصم",
    )
)

ASK_WHICH_PRODUCT = "تقصد {product}؟"

ASK_WHICH_SERVICE = (
    "تقصد أنهي خدمة؟ اكتب اسمها وأجيبلك السعر."
)

# What he is asked when the question names two periods at once.
ASK_WHICH_PERIOD = (
    "تقصد السعر الشهري ولا السنوي؟"
)


@dataclass(frozen=True)
class FollowUp:
    """What the composer should search, and whether to ask him back."""

    question: str
    subject: str | None
    asks_back: bool
    ask: str = ""


def _qualifier_cores() -> frozenset[str]:
    """The words that change what is asked: plan, period and market markers."""
    cores: set[str] = set()
    for groups in (sourcing.TIER_MARKERS, sourcing.PERIODS, sourcing.LOCALE_MARKERS):
        for markers in groups.values():
            for marker in markers:
                for token in sourcing.tokens(marker):
                    cores.add(token)
                    cores.add(_strip_prefixes(token))
    return frozenset(core for core in cores if len(core) >= 3)


_PREFIXES = ("ال", "و", "ل", "ب", "ف", "ك")


def _strip_prefixes(token: str) -> str:
    """«للعايله» -> «عايله»: Arabic glues its prepositions to the word."""
    out = token
    changed = True
    while changed:
        changed = False
        for prefix in _PREFIXES:
            if out.startswith(prefix) and len(out) - len(prefix) >= 3:
                out = out[len(prefix):]
                changed = True
    return out


QUALIFIER_CORES = _qualifier_cores()


# The words that are the machinery of asking rather than a subject. «سعرها»
# and its glued forms are here because «وسعرها كام؟» is the same question as
# «وكام؟», and carrying the word into the search would be noise he never typed.
ASK_WORDS = frozenset(
    {
        "اشتراك", "باقه", "خدمه", "سعر", "سعرها", "سعره", "سعرهم", "اسعار",
        "كام", "بكام", "بكم", "تمن", "price", "cost", "how", "much",
    }
)


def is_qualifier(token: str) -> bool:
    """True when the token names a plan, a period or a market."""
    if token in RELATIVE_TIME or _strip_prefixes(token) in RELATIVE_TIME:
        return True
    if _weak_strip(token) in RELATIVE_TIME:
        return True
    stripped = _strip_prefixes(token)
    if token in QUALIFIER_CORES or stripped in QUALIFIER_CORES:
        return True
    for core in QUALIFIER_CORES:
        if len(stripped) >= 3 and (stripped.startswith(core) or core.startswith(stripped)):
            return True
    return False


# The closed grammatical class: prepositions, fillers, vocatives and the
# particles of his dialect. This list is finite and stable in a way brand names
# never are, which is why the follow-up test is written against it and not
# against the alias table: a missed filler reverts to the stall he complained
# about, and a missed brand would inherit the last product's price.
FUNCTION_WORDS = frozenset(
    {
        # prepositions and connectors
        "في", "فى", "على", "علي", "عن", "من", "الى", "إلى", "مع", "عند",
        "حتى", "بعد", "قبل", "خلال", "غير", "بدون", "بين", "ثم", "او",
        "أو", "لكن", "ولا",
        # fillers and dialect particles
        "بقى", "كده", "كدا", "خالص", "بس", "لو", "سمحت", "سمحتي", "يا",
        "كيميت", "kemet", "كمان", "كذلك", "بعدين", "طب", "طيب", "برضو",
        "برضه", "اه", "أه", "ايوه", "أيوه", "ماشي", "تمام", "دلوقتي",
        # question particles
        "هل", "ازاي", "إزاي", "ليه", "لماذا", "امتى", "امتي", "فين",
        # manner and stance. A list, and the one place a list is accepted:
        # there is no rule that decides whether «بجد» is about the question or
        # the subject of one.
        "يعني", "بالظبط", "بجد", "تقريبا", "مبدئيا", "بصراحه", "حاليا",
        "حالا", "الان", "تاني", "مره", "الاخر", "لوحدي", "الواحد", "ده",
        "دي", "دا", "دول",
        # politeness and the names he calls it without «يا»
        "فضلك", "رجاء", "اذنك", "بعد", "يسطا", "معلم", "زعيم", "باشا",
        "صاحبي", "اخويا", "كابتن", "علي", "طول",
        # time adverbs he uses without a period marker: «من زمان» is when, not
        # what, so it cannot be the subject of a price question.
        "زمان", "زمانه", "بقالي", "من زمان",
    }
)

# Expressions of relative time: pointers to a period rather than its name.
RELATIVE_TIME = frozenset(
    {
        "الجاي", "الجديد", "القادم", "اللي", "فات", "الماضي", "النهارده",
        "النهاردة", "بكره", "بكرة", "امبارح", "الخصم", "خصم",
    }
)

# How he pays, and what the price includes. These ride on a preposition
# («على فودافون كاش»), and only then are they machinery: «بكام اشتراك
# فودافون؟» names a product and must not be treated as a follow-up.
PAYMENT_WORDS = frozenset(
    {
        "ضريبه", "فاتوره", "كاش", "فودافون", "فودافونكاش", "محفظه", "فيزا",
        "كارت", "تحويل", "تقسيط", "دفع", "دفعه", "cash", "tax", "vat",
    }
)


# His spelling and the tokeniser's differ on the final alef maqsura, so both
# lists are stored the way tokens() hands them back.
FUNCTION_WORDS = frozenset(sourcing.normalise(word) for word in FUNCTION_WORDS)
PAYMENT_WORDS = frozenset(sourcing.normalise(word) for word in PAYMENT_WORDS)
# The names he calls the bot by are machinery when they open a message and a
# subject when they sit inside a condition: «وطب لو دفعت مع صاحبي؟» is about
# paying with a friend, not about the friend.
CONDITION_STOP = frozenset(
    sourcing.normalise(word)
    for word in ("يا", "يسطا", "معلم", "زعيم", "باشا", "صاحبي", "اخويا", "كابتن")
)


def _condition_word(token: str) -> bool:
    """Machinery as it counts inside a condition."""
    return is_machinery(token) and token not in CONDITION_STOP and _strip_prefixes(token) not in CONDITION_STOP


def _condition_parts(body: str) -> tuple[list[str], list[str]] | None:
    """(what came before the opener, the condition itself) or None.

    «وكام لو دفعته سنة؟» splits at «لو»: everything before it is how he asks,
    what follows is a condition. Position decides, and it decides differently
    in each direction: an unknown word before the opener is a name he gave
    («بكام اشتراك توليت؟»), an unknown word after it is a word the condition
    may not hold.
    """
    tokens = sourcing.tokens(body)
    keys = [sourcing.normalise(token) for token in tokens]
    for index, key in enumerate(keys):
        # The conjunction is glued to the word, so every opener is checked
        # with and without a leading «و»: that is how «وانا» and «وأنا» and
        # «و انا» all arrive, and it stops the next variant missing.
        bare = key[1:] if key.startswith("و") and len(key) > 2 else key
        opener = bare if bare in CONDITION_OPENERS else (key if key in CONDITION_OPENERS else None)
        if opener is not None:
            after = index + 1
            if opener in ("لو", "في") and after < len(keys) and keys[after] in ("كنت", "حال"):
                after += 1
            return tokens[:index], tokens[after:]
        # A bare pronoun opens a condition only when a paying verb follows:
        # «وانا بدفع كاش» is a condition, «انا» on its own is not.
        if bare in ("انا", "أنا") and index + 1 < len(keys) and (
            keys[index + 1] in PAYING_VERBS
            or _strip_prefixes(keys[index + 1]) in PAYING_VERBS
        ):
            return tokens[:index], tokens[index + 1:]
    return None


def _weak_strip(token: str) -> str:
    """«دلوقتي» and «دلوقت» are one word: the final weak letter goes."""
    while len(token) > 3 and token[-1] in "يىه":
        token = token[:-1]
    return token


# The tokeniser strips «ال» from the front of a word, so the class is stored
# with both spellings: «الجاي» arrives as «جاي».
def _forms(word: str) -> tuple[str, ...]:
    return (
        word,
        _strip_prefixes(word),
        _weak_strip(word),
        _weak_strip(_strip_prefixes(word)),
    )


FUNCTION_WORDS = frozenset(form for word in FUNCTION_WORDS for form in _forms(word))
RELATIVE_TIME = frozenset(form for word in RELATIVE_TIME for form in _forms(word))


def is_machinery(token: str) -> bool:
    """A word that asks, qualifies or joins, rather than naming something."""
    forms = {
        token,
        _strip_prefixes(token),
        _weak_strip(token),
        _weak_strip(_strip_prefixes(token)),
    }
    return bool(forms & (CONTINUATIONS | ASK_WORDS | FUNCTION_WORDS | MONEY_MODIFIERS))


def products_in(text: str | None) -> list[str]:
    """Every product the alias table recognises in the text, in order.

    The table is the shipped one, so this module can never disagree with the
    gate about what counts as a product name.
    """
    found: list[str] = []
    for token in sourcing.tokens(text):
        canonical = canonical_product(token)
        if canonical in PRODUCT_ALIASES and canonical not in found:
            found.append(canonical)
    return found


def is_followup(text: str | None) -> bool:
    """True when the message asks about something it does not name.

    Naming something is not the same as naming a product the alias table
    holds. «بكام اشتراك توليت؟» names a brand the table has never heard of,
    and treating it as a follow-up would hand him the last product's price
    with a source attached - the worst answer this system can give. So any
    entity the message carries that is not a continuation, a qualifier or a
    question word means the message carries its own subject and is left alone.
    """
    body = (text or "").strip()
    if not body or products_in(body):
        return False
    tokens = sourcing.tokens(body)
    if not tokens or len(tokens) > MAX_FOLLOWUP_TOKENS:
        return False
    # Everything after a vocative is how he addresses the bot, not what he is
    # asking about: one rule covers any name he invents for it.
    parts = _condition_parts(body)
    if parts is not None:
        before, after = parts
        if not all(_condition_word(t) or is_qualifier(t) for t in before):
            return False
        return all(
            _condition_word(t) or is_qualifier(t) or t in PAYING_VERBS
            or _strip_prefixes(t) in PAYING_VERBS
            or t in PAYMENT_WORDS or _strip_prefixes(t) in PAYMENT_WORDS
            or t in CONDITION_ACTS or _strip_prefixes(t) in CONDITION_ACTS
            for t in after
        )
    vocative = False
    for index, token in enumerate(tokens):
        if token == "يا":
            vocative = True
            continue
        if vocative:
            continue
        if is_machinery(token) or is_qualifier(token):
            continue
        if token in PAYMENT_WORDS or _strip_prefixes(token) in PAYMENT_WORDS:
            # A payment word names the payment method only where it is not
            # naming a plan: «اشتراك فودافون» is a subscription he is asking
            # about, «وكام كاش؟» is the same price by another method.
            previous = tokens[index - 1] if index else ""
            if previous not in _PLAN_NOUNS:
                continue
        return False
        # It carries a word of its own: a subject, even one the alias table
        # has never heard of. Left alone, so it ends honestly instead of
        # inheriting the last product's price.
        return False
    # A message has to ask something. «تمام» is a filler and nothing else, so
    # without this condition it resolves against the last product and the reply
    # repeats a price nobody asked for - the acknowledgement direction.
    asks = sourcing.question_profile(body).intent in ASK_INTENTS or any(
        token in ASK_WORDS or _strip_prefixes(token) in ASK_WORDS
        or _weak_strip(token) in ASK_WORDS
        for token in tokens
    )
    return asks


def resolve(text: str | None, history: object = ()) -> FollowUp:
    """The question to search, and the subject it was carried from.

    A full question is returned exactly as he wrote it: the resolver never
    rewrites a message that names its own subject, so nothing that answers
    today can change because of a turn earlier in the conversation.
    """
    body = (text or "").strip()
    if not is_followup(body):
        return FollowUp(question=body, subject=None, asks_back=False)

    if len(_periods_named(body)) > 1:
        # «في الشهر ولا في السنة؟» is asking to compare two periods. A question
        # carrying both would be answered by a sentence stating either one.
        return FollowUp(question=body, subject=None, asks_back=True,
                        ask=ASK_WHICH_PERIOD)
    anchor_text, subject = _anchor(history)
    parts = _condition_parts(body)
    if subject is not None and parts is not None:
        acts = [
            token
            for token in parts[1]
            if token in CONDITION_ACTS or _strip_prefixes(token) in CONDITION_ACTS
        ]
        if acts:
            # The condition holds an act the three classes do not: confirm the
            # subject in one word rather than hand him the last product's
            # price for a question that may not be about it.
            return FollowUp(
                question=body,
                subject=subject,
                asks_back=True,
                ask=ASK_WHICH_PRODUCT.format(product=subject),
            )
    if subject is None:
        asks_back = sourcing.question_profile(body).intent in ASK_INTENTS
        return FollowUp(question=body, subject=None, asks_back=asks_back)
    return FollowUp(
        question=_compose(anchor_text, body),
        subject=subject,
        asks_back=False,
    )


def _anchor(history: object) -> tuple[str, str | None]:
    """The last thing he said that named a product, and which product.

    A question is preferred over a statement: «بكام اشتراك أنغامي؟» is the
    subject of what follows, while «أنا بدفع 49 في نتفليكس» is a fact about
    him that a later «وكام؟» is not asking to extend. Both are used, in that
    order, and only his own turns count.
    """
    turns = list(history or ())
    fallback: tuple[str, str | None] = ("", None)
    seen = 0
    for turn in reversed(turns):
        if not isinstance(turn, dict):
            continue
        if str(turn.get("direction") or "") != "inbound":
            continue
        seen += 1
        if seen > MAX_ANCHOR_TURNS:
            break
        body = str(turn.get("text") or "")
        names = products_in(body)
        if not names:
            continue
        if sourcing.question_profile(body).intent in ASK_INTENTS:
            return body, names[0]
        if not fallback[1]:
            fallback = (body, names[0])
    return fallback


def periods_named(text: str | None) -> set[str]:
    """Every period a sentence names. Two of them is a comparison, not a fact."""
    return _periods_named(text or "")


def _periods_named(body: str) -> set[str]:
    """Which periods the message names, read by the period table itself."""
    found: set[str] = set()
    for period, markers in sourcing.PERIODS.items():
        if any(sourcing.has_marker(body, marker) for marker in markers):
            found.add(period)
    return found


def _compose(anchor_text: str, body: str) -> str:
    """The subject's own question with the qualifiers he just added.

    Only the words that change what is being asked are carried over: the plan
    or period he named («للعائلة»), never the ask word itself. A bare «وكام؟»
    adds nothing and the subject's question stands alone. The point is that the
    gate is handed a question as clean as the one he would have typed, so a
    follow-up cannot be answered by a sentence that only shares its noise.
    """
    head = " ".join((anchor_text or "").split()).rstrip("؟?").strip()
    # Only the words that change what is asked travel with the subject. Any
    # other word would become a product token in the gate's eyes, and a
    # sentence that merely shares it could then answer the question.
    qualifiers = [
        token
        for token in sourcing.tokens(body)
        if is_qualifier(token)
        or token in PAYMENT_WORDS
        or _strip_prefixes(token) in PAYMENT_WORDS
        or token in MONEY_MODIFIERS
    ]
    # The condition's own words travel, minus the verb that frames them:
    # «لو دفعته سنة» asks the price for a year, not for a year of him paying.
    parts = _condition_parts(body)
    if parts is not None:
        # The verb frames the condition; it is never part of the question.
        qualifiers = [
            token
            for token in qualifiers
            if token not in PAYING_VERBS and _strip_prefixes(token) not in PAYING_VERBS
        ]
        for token in parts[1]:
            if token in PAYING_VERBS or _strip_prefixes(token) in PAYING_VERBS:
                continue
            if token not in qualifiers:
                qualifiers.append(token)
    tail = " ".join(qualifiers)
    if not head:
        return tail
    if not tail:
        return head
    return f"{head} {tail}"
