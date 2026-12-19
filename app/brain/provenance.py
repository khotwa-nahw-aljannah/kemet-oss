"""Provenance on request: where did that figure come from?

The claim ledger records, for every checkable sentence KEMET sends, the page
sentence that carried it, and records the sentences it cut because nothing
carried them. This module reads that back to the student when he asks. It
answers only from stored rows: no model call, no search, no re-fetch, and no
sentence of its own about what a source says. The words he sees are the words
that were on the page.

Which reply he means is decided by the turn, never by a guess: the reply
just before his question, or, when he names a figure or a product, the
recent reply that carried it. If two recent replies carry it and say
different things, it asks which one. The read function returns the stored
evidence hash and the fetch time with each span, so a later check that
re-reads the page can sit behind it without a rewrite.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app.brain import claim_ledger, sourcing

LOOKBACK_TURNS = 5
MAX_CLAIMS_SHOWN = 4
MAX_CHOICES = 3
TIMEZONE = ZoneInfo("Africa/Cairo")

def no_such_figure(figures: list[str]) -> str:
    named = " و ".join(figures)
    return f"مفيش رد قريب فيه {named}. تقصد رد تاني؟"


def no_source_for_figure(figures: list[str]) -> str:
    named = " و ".join(figures)
    return f"مفيش مصدر محفوظ لـ {named}. اسألني عنه تاني وأنا أدور."


NO_SAVED_SOURCE = (
    "مفيش مصدر محفوظ للرد ده. اسألني تاني عن المعلومة وأنا أدور عليها."
)

_FROM_WHERE = ("من فين", "منين")
_KNEW = {
    "عرفت", "عرفتي", "عرفتها", "عرفته", "جبت", "جبتها", "جبته", "جبتي",
    "لقيت", "لقيتها", "لقيته", "قريت", "قريتها", "قريته", "خدت", "اخدت",
}
_DEMONSTRATIVE = {"ده", "دي", "دا", "دول", "دى"}
_ABOUT = {
    "كلام", "رقم", "سعر", "اسعار", "رد", "معلومه", "معلومات", "تاريخ",
    "ميعاد", "موعد", "جواب", "اجابه",
}
_ACTION = {
    "اشتري", "اشتر", "اجيب", "اجيبه", "احجز", "اشترك", "اسجل", "اروح",
    "الاقي", "القي", "ادفع", "احمل", "انزل", "اشتريه", "اشتريها", "ابعت",
    "اسافر", "اعمل", "اطلب",
}
_SOURCE_WORDS = {"مصدر", "مصدره", "مصدرها", "مصادر", "source", "sources"}
_FUNCTION = {
    "من", "فين", "منين", "في", "علي", "على", "الي", "اللي", "كده", "ازاي",
    "انتي", "انا", "احنا", "ليه", "هو", "هي", "دلوقتي", "امبارح", "قبل",
}
_FILLERS = {
    "ايه", "اي", "انت", "ممكن", "لو", "سمحت", "قولي", "هو", "هي", "طب",
    "بس", "يعني", "تاني", "بتاع", "بتاعك", "بتاعه", "بتاعها", "ال", "و",
}


def asks_for_source(text_body: str | None) -> bool:
    """Is he asking where a figure or a statement of mine came from?"""
    body = sourcing.normalise(text_body)
    if not body:
        return False
    words = sourcing.tokens(body)
    if not words:
        return False
    padded = " " + " ".join(words) + " "

    if "where did you get" in body or "where is that from" in body:
        return True

    asks_where = any(f" {phrase} " in padded for phrase in _FROM_WHERE)
    if asks_where:
        if any(word in _KNEW for word in words):
            return True
        names_a_thing = any(word in _DEMONSTRATIVE or word in _ABOUT for word in words)
        ends_asking = any(
            padded.rstrip().endswith(" " + phrase) for phrase in _FROM_WHERE
        )
        if names_a_thing and ends_asking and not any(w in _ACTION for w in words):
            return True

    if any(word in _SOURCE_WORDS for word in words):
        rest = [
            word
            for word in words
            if word not in _SOURCE_WORDS and word not in _FILLERS
        ]
        # "مصدر الكلام ده" and "ايه المصدر" are about the reply; "ايه مصدر
        # الدخل" is a different question and goes to the model as usual.
        return all(word in _DEMONSTRATIVE or word in _ABOUT for word in rest)
    return False


@dataclass(frozen=True)
class Span:
    kind: str
    quote: str
    url: str | None
    domain: str | None
    evidence_hash: str | None
    fetched_at: datetime | None


@dataclass(frozen=True)
class StoredClaim:
    sentence: str
    claim_type: str
    figure: str | None
    subject_key: str | None
    status: str
    spans: tuple[Span, ...]


@dataclass(frozen=True)
class StoredReply:
    turn_id: str
    question: str
    claims: tuple[StoredClaim, ...]


_TURNS_SQL = text("""
    SELECT id::text
    FROM public.kemet_turns
    WHERE owner_id = :owner_id
      AND status = 'answered'
      AND id::text <> :current_turn
    ORDER BY COALESCE(answered_at, created_at) DESC
    LIMIT :limit
""")

_TURN_TEXT_SQL = text("""
    SELECT id::text, text
    FROM public.kemet_turns
    WHERE owner_id = :owner_id AND id::text = ANY(:ids)
""")

_CLAIMS_SQL = text("""
    SELECT c.id::text, c.turn_id, c.sentence, c.claim_type, c.figure,
           c.subject_key, c.status,
           s.source_kind, s.quote, s.url, s.domain, s.evidence_hash,
           s.fetched_at
    FROM public.kemet_claims c
    LEFT JOIN public.kemet_claim_spans s ON s.claim_id = c.id
    WHERE c.owner_id = :owner_id AND c.turn_id = ANY(:ids)
    ORDER BY c.created_at, c.id, s.position
""")


async def recent_replies(
    session: Any,
    *,
    owner_id: UUID,
    current_turn: str | None,
    limit: int = LOOKBACK_TURNS,
) -> list[StoredReply]:
    """This owner's last answered turns, newest first, with their claims.

    A turn with no claims is still returned: the reply he is pointing at may
    be one that stated nothing checkable, and that is an answer too. Turns
    that were only him asking for a source are not replies he can point at.
    """
    rows = (
        await session.execute(
            _TURNS_SQL,
            {
                "owner_id": owner_id,
                "current_turn": current_turn or "",
                "limit": limit * 3,
            },
        )
    ).all()
    ids = [row[0] for row in rows]
    if not ids:
        return []
    texts = {
        row[0]: row[1]
        for row in (
            await session.execute(
                _TURN_TEXT_SQL, {"owner_id": owner_id, "ids": ids}
            )
        ).all()
    }
    ids = [turn for turn in ids if not asks_for_source(texts.get(turn))][:limit]
    if not ids:
        return []

    grouped: dict[str, dict[str, dict[str, Any]]] = {turn: {} for turn in ids}
    for row in (
        await session.execute(_CLAIMS_SQL, {"owner_id": owner_id, "ids": ids})
    ).all():
        claim_id, turn, sentence, ctype, figure, subject, status = row[:7]
        claim = grouped[turn].setdefault(
            claim_id,
            {
                "sentence": sentence,
                "claim_type": ctype,
                "figure": figure,
                "subject_key": subject,
                "status": status,
                "spans": [],
            },
        )
        if row[7] is not None or row[8] is not None:
            claim["spans"].append(
                Span(
                    kind=row[7] or "web",
                    quote=row[8] or "",
                    url=row[9],
                    domain=row[10],
                    evidence_hash=row[11],
                    fetched_at=row[12],
                )
            )
    return [
        StoredReply(
            turn_id=turn,
            question=texts.get(turn) or "",
            claims=tuple(
                StoredClaim(
                    sentence=data["sentence"],
                    claim_type=data["claim_type"],
                    figure=data["figure"],
                    subject_key=data["subject_key"],
                    status=data["status"],
                    spans=tuple(data["spans"]),
                )
                for data in grouped[turn].values()
            ),
        )
        for turn in ids
    ]


_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789..")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _numbers(text_body: str | None) -> set[str]:
    return set(_NUMBER.findall((text_body or "").translate(_ARABIC_DIGITS)))


def _named(question: str | None) -> tuple[set[str], list[str]]:
    return _numbers(question), claim_ledger.products_asked(question)


def _claim_matches(
    claim: StoredClaim,
    figures: set[str],
    products: list[str],
    question: str = "",
) -> bool:
    """Does this claim carry what he named?

    A reply often never repeats the product: it answers «شاهد بكام؟» with
    «الاشتراك بـ 13.99». The product is then the one in the question that
    turn answered, which is stored with the turn.
    """
    if figures and figures & _numbers(f"{claim.figure or ''} {claim.sentence}"):
        return True
    if products:
        have = set(claim_ledger.products_asked(claim.sentence))
        have |= set(claim_ledger.products_asked(question))
        if claim.subject_key:
            have |= set(claim_ledger.products_asked(claim.subject_key))
        return bool(have & set(products))
    return False


def _fingerprint(reply: StoredReply, figures: set[str], products: list[str]) -> tuple:
    return tuple(
        sorted(
            (claim.figure or "", claim.status)
            for claim in reply.claims
            if _claim_matches(claim, figures, products, reply.question)
        )
    )


@dataclass(frozen=True)
class Pick:
    reply: StoredReply | None = None
    choices: tuple[StoredReply, ...] = ()


def _content_words(question: str | None) -> list[str]:
    """What he names: the words that are not the shape of a source question."""
    skip = (
        _FUNCTION | _FILLERS | _KNEW | _DEMONSTRATIVE | _ABOUT | _SOURCE_WORDS
    )
    return [
        word
        for word in sourcing.tokens(question)
        if word not in skip and not word.isdigit()
    ]


def missing_figures(replies: list[StoredReply], question: str | None) -> list[str]:
    """Figures he named that no recent reply carried, in the order he wrote them."""
    carried_text = " ".join(
        f"{claim.sentence} {claim.figure or ''}"
        for reply in replies
        for claim in reply.claims
    )
    # A number in the question a reply answered is part of that exchange: «أيوه،
    # ده السعر الرسمي» to «شاهد بـ 49 جنيه؟» is about 49 without repeating it.
    carried = _numbers(carried_text) | _numbers(
        " ".join(reply.question for reply in replies)
    )
    seen: list[str] = []
    for number in _NUMBER.findall((question or "").translate(_ARABIC_DIGITS)):
        if number not in carried and number not in seen:
            seen.append(number)
    return seen


def words_resolve(replies: list[StoredReply], question: str | None) -> bool:
    """Does every word he names point at something a recent reply carried?

    A where-from question is a source question only when it does. «منين خدت
    كورس الفيزياء» names a course no reply of mine mentioned, so it is an
    ordinary question and goes to the model. Never refused on shape alone.
    """
    carried_text = " ".join(
        f"{claim.sentence} {claim.figure or ''} {reply.question}"
        for reply in replies
        for claim in reply.claims
    )
    carried = set(sourcing.tokens(carried_text))
    carried_products = set(claim_ledger.products_asked(carried_text))
    for word in _content_words(question):
        if word in carried:
            continue
        if set(claim_ledger.products_asked(word)) & carried_products:
            continue
        return False
    return True


def pick_reply(replies: list[StoredReply], question: str | None) -> Pick:
    """The reply he means, or the replies he might mean, or none."""
    if not replies:
        return Pick()
    figures, products = _named(question)
    if not figures and not products:
        return Pick(reply=replies[0])

    matching = [
        reply
        for reply in replies
        if any(
            _claim_matches(claim, figures, products, reply.question)
            for claim in reply.claims
        )
    ]
    if not matching:
        return Pick()
    if len(matching) == 1:
        return Pick(reply=matching[0])
    first = _fingerprint(matching[0], figures, products)
    if all(_fingerprint(reply, figures, products) == first for reply in matching[1:]):
        return Pick(reply=matching[0])
    return Pick(choices=tuple(matching[:MAX_CHOICES]))


def _date_of(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    return moment.astimezone(TIMEZONE).strftime("%d/%m/%Y")


def _source_block(span: Span) -> str:
    quote = (span.quote or "").strip()
    if span.kind == "context":
        return f"«{quote}»\nده من كلامك انت في المحادثة، مش من موقع."
    where = span.domain or span.url or "مصدر بدون اسم"
    line = f"المصدر: {where}"
    if span.url and span.domain and span.url != span.domain:
        line += f" ({span.url})"
    when = _date_of(span.fetched_at)
    if when:
        line += f" · اتقرا يوم {when}"
    return f"«{quote}»\n{line}"


def _shown(reply: StoredReply, question: str | None) -> list[StoredClaim]:
    figures, products = _named(question)
    if figures or products:
        picked = [
            c
            for c in reply.claims
            if _claim_matches(c, figures, products, reply.question)
        ]
        if picked:
            return picked
    return list(reply.claims)


def compose(pick: Pick, question: str | None) -> str:
    """The answer, from stored rows only."""
    if pick.choices:
        listed = [
            shown[0].sentence.strip()
            for shown in (_shown(reply, question) for reply in pick.choices)
            if shown
        ]
        if len(listed) > 1:
            options = " ولا ".join("اللي فيه «%s»" % s for s in listed)
            return f"تقصد أنهي رد؟ {options}؟"
        return NO_SAVED_SOURCE
    if pick.reply is None or not pick.reply.claims:
        return NO_SAVED_SOURCE

    sourced: list[str] = []
    seen: set[tuple[str, str]] = set()
    unsourced: list[str] = []
    shown_claims = _shown(pick.reply, question)
    left_out = max(0, len(shown_claims) - MAX_CLAIMS_SHOWN)
    for claim in shown_claims[:MAX_CLAIMS_SHOWN]:
        if claim.status == "sourced" and claim.spans:
            span = claim.spans[0]
            key = (span.quote, span.url or "")
            if key in seen:
                continue
            seen.add(key)
            sourced.append(_source_block(span))
        else:
            unsourced.append(claim.sentence.strip())

    parts = list(sourced)
    if unsourced:
        listed = " / ".join(f"«{sentence}»" for sentence in unsourced)
        parts.append(
            "وفي جزء شلته من ردي لأن ملقيتلوش مصدر: " + listed
        )
    if not parts:
        return NO_SAVED_SOURCE
    if left_out:
        parts.append(
            f"وفي {left_out} جمل تانية في الرد ده. "
            "اسألني عن أي واحدة وأجيبلك مصدرها."
        )
    return "\n\n".join(parts)


async def answer(
    session: Any,
    *,
    owner_id: UUID,
    question: str | None,
    current_turn: str | None,
) -> str | None:
    """The reply to a source question, or None when it is not one here.

    None means the question goes to the model: it is not about a reply, what
    he names is not in a recent reply, or there is no turn to look up.
    """
    if not asks_for_source(question):
        return None
    if not current_turn:
        # No turn to look up on this channel: say nothing about what was or
        # was not saved. The question goes on to the model.
        return None
    replies = await recent_replies(
        session, owner_id=owner_id, current_turn=current_turn
    )
    if not words_resolve(replies, question):
        return None
    absent = missing_figures(replies, question)
    if absent:
        # He named a number, the rest of what he said points at what I did
        # say, and no recent reply carried that number: tell him so, plainly.
        return no_such_figure(absent)
    picked = pick_reply(replies, question)
    figures = _NUMBER.findall((question or "").translate(_ARABIC_DIGITS))
    if figures and picked.reply is None and not picked.choices:
        # He named a number, a reply of mine was about it, but no saved span
        # carries it: say so. Never a neighbouring span.
        return no_source_for_figure(list(dict.fromkeys(figures)))
    return compose(picked, question)
