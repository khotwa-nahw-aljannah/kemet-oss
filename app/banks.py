"""The ministry question banks as a source KEMET can answer from.

The web does not hold the Arabic curriculum, so a textbook question used to
end in "I found no clear source". The banks do hold it: every item carries the
question, its four options, the right one, an explanation, and the page of the
book it was checked against.

The index is plain tf-idf over the question, the options and the explanation.
No model call, no dependency, no semantic search: a passage that shares the
question's rare words wins.

Nothing here invents anything. An answer is the bank item's own explanation
and its own page, or it is nothing at all.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Awaitable, Callable, Sequence

logger = logging.getLogger(__name__)

ENV_DIR = "KEMET_BANKS_DIR"
DEFAULT_DIR = "/srv/banks"

MIN_SHARED_TOKENS = 2
COVERAGE = 0.5
COMMON_TERM_SHARE = 0.10
# One word is enough when it is genuinely rare in the banks. A short question
# («إيه حد السرقة؟») has nothing else to match on, and the two-token rule was
# silently refusing every one of them.
RARE_ALONE_SHARE = 0.02
# How many candidates the yes/no check may look at, in rank order. One was too
# few: the right item is often second («صفة كفارة اليمين» behind «المكفر في
# كفارة اليمين»). The order is fixed, so the answer stays the same every run.
VERIFY_CANDIDATES = 3
BM25_K1 = 1.2
BM25_B = 0.75
RESULTS_LIMIT = 3

_STOP = frozenset(
    """
    من في على الى إلى عن مع هذا هذه ذلك تلك التي الذي التى ما لا لم لن
    هو هي هم ان أن إن كان كانت يكون تكون قد لقد ثم أو او كل بعض غير بين
    عند عندما حيث كما لكن لكنه وهو وهى فيه فيها به بها له لها منه منها
    ايه إيه يعنى يعني اللى اللي ده دى دا كده كدا فين ازاي إزاي ليه لية ممكن
    عايز عاوز نفسي حاجة حاجه كام امتى إمتى بيقول يقول بتقول اذكر اشرح
    اكتب وضح عرف قارن علل حل فرق
    """.split()
)

_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")
_FOLD = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}
)
_PUNCT = re.compile(r"[^\w\u0621-\u064A]+")
# Arabic punctuation lives inside the Arabic block, so the class above keeps
# it: «الحاملات؟» was one token and never matched «الحاملات».
_ARABIC_PUNCT = re.compile(r"[\u060C\u061B\u061F\u066A-\u066D\u06D4\u00AB\u00BB]")


def normalise(text: str) -> str:
    body = _DIACRITICS.sub("", text or "")
    body = body.translate(_FOLD)
    body = _ARABIC_PUNCT.sub(" ", body)
    body = _PUNCT.sub(" ", body)
    return " ".join(body.split()).lower()


def tokens(text: str) -> list[str]:
    """Content tokens: folded, no stopwords, three letters or more."""
    return [t for t in normalise(text).split() if len(t) >= 3 and t not in _STOP]


@dataclass(frozen=True)
class Hit:
    """One bank item that matched, with everything needed to cite it."""

    leaf: str
    bank_name: str
    source: str
    pages: str
    question: str
    options: list[str]
    correct: int
    explanation: str
    score: float
    computed: bool

    @property
    def answer_text(self) -> str:
        if 0 <= self.correct < len(self.options):
            return self.options[self.correct]
        return ""

    @property
    def key(self) -> str:
        return f"{self.leaf}:{self.question}"

    @property
    def citation(self) -> str:
        return "%s، صفحة %s" % (self.source, self.pages)


@dataclass
class Index:
    passages: list[dict[str, Any]] = field(default_factory=list)
    postings: dict[str, list[int]] = field(default_factory=dict)
    doc_freq: Counter = field(default_factory=Counter)
    keywords: dict[str, int] = field(default_factory=dict)
    count: int = 0


def _meta_computed(meta: dict[str, Any]) -> bool:
    """Was this bank's answer computed rather than copied from the book?"""
    checked = str(meta.get("checked") or "")
    if "محسوب" in checked or "مستنتج" in checked or "استنتاج" in checked:
        return True
    provenance = meta.get("provenance") or {}
    if isinstance(provenance, dict):
        for key, value in provenance.items():
            if ("محسوب" in str(key) or "مستنتج" in str(key)) and value:
                return True
    return False


_PREFIXES = ("وال", "بال", "كال", "فال", "ال", "لل")
_PARTICLES = ("و", "ف", "ب")
_SUFFIXES = ("ها", "ان", "ات", "ون", "ين", "يه", "نا", "كم", "هم", "ه", "ي")


def _stem(term: str) -> str:
    """A rough Arabic stem: drop the article and the plural ending.

    «وبالكفارات» and «كفارة» are the same word to a student and two words to
    the index, so a second pass indexes and asks with this stem. Only the
    prefixes a word can carry without being a different word are stripped:
    «ال» and its cousins, and «و»/«ف»/«ب» when four letters are left. «ك» and
    «ل» are left alone, because «كفارة» and «لكن» merely start with them and
    stripping one turns «كفارة» into «فار».

    It is only ever a second pass: the exact index is always asked first, so
    this can add an answer and never replace one.
    """
    word = term
    if len(word) > 4:
        for prefix in _PREFIXES:
            if word.startswith(prefix) and len(word) - len(prefix) >= 3:
                word = word[len(prefix):]
                break
        else:
            # A single letter is the conjunction or a preposition only when a
            # real word is left: «وكفارة» yes, «كتاب» no, because «تاب» would
            # merge it with «تابع».
            for particle in _PARTICLES:
                if word.startswith(particle) and len(word) - len(particle) >= 4:
                    word = word[len(particle):]
                    break
    if len(word) > 3:
        for suffix in _SUFFIXES:
            if word.endswith(suffix) and len(word) - len(suffix) >= 3:
                word = word[: -len(suffix)]
                break
    return word


def _stemmed_tokens(text: str) -> list[str]:
    return [stemmed for stemmed in (_stem(t) for t in tokens(text)) if stemmed]


def _load(directory: str, stemmed: bool = False) -> Index:
    index = Index()
    root = Path(directory)
    if not root.is_dir():
        logger.info("no banks directory at %s", directory)
        return index
    for meta_path in sorted(root.glob("*.meta.json")):
        leaf = meta_path.name[: -len(".meta.json")]
        bank_path = root / (leaf + ".json")
        if not bank_path.is_file():
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            items = json.loads(bank_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("bank unreadable: %s", leaf)
            continue
        if not isinstance(items, list):
            continue
        computed = _meta_computed(meta)
        for item in items:
            if not isinstance(item, dict):
                continue
            explanation = str(item.get("explanation") or "")
            options = [str(x) for x in (item.get("options") or [])]
            question = str(item.get("q") or "")
            try:
                correct = int(item.get("correct"))
            except (TypeError, ValueError):
                correct = -1
            if not explanation or not question or not options:
                continue
            # A worked example is not a question anyone asks. Leaving those
            # in the index is what let a question about equilibrium shift
            # match an item that only showed how to read Kc values.
            if question.strip().startswith(("تمرين", "مثال")):
                continue
            # Match the student's wording against the bank's own question,
            # not against the book's prose: the 25 items in each bank are
            # written the way a question is asked, and the right option is
            # already checked against the page. The chapter title goes in
            # once, because it names the topic in a few words.
            right = options[correct] if 0 <= correct < len(options) else ""
            terms = (
                _stemmed_tokens
                if stemmed
                else tokens
            )(
                " ".join(
                    [str(meta.get("bank_name") or ""), question, right]
                )
            )
            if not terms:
                continue
            pid = len(index.passages)
            index.passages.append(
                {
                    "leaf": leaf,
                    "bank_name": str(meta.get("bank_name") or ""),
                    "source": str(meta.get("source") or ""),
                    "pages": str(meta.get("source_pages") or ""),
                    "question": question,
                    "options": options,
                    "correct": correct,
                    "explanation": explanation,
                    "computed": computed,
                    "keyword": str(item.get("keyword") or ""),
                    "ayah_key": str(item.get("ayah_key") or ""),
                    "surah": str(item.get("surah") or ""),
                    "length": len(terms),
                    "tf": Counter(terms),
                }
            )
            for term in set(terms):
                index.postings.setdefault(term, []).append(pid)
                index.doc_freq[term] += 1
            keyword = normalise(str(item.get("keyword") or ""))
            if keyword:
                index.keywords[keyword] = pid
    index.count = len(index.passages)
    logger.info("banks indexed: %d items from %s", index.count, directory)
    return index


@lru_cache(maxsize=4)
def _index(directory: str, stemmed: bool = False) -> Index:
    return _load(directory, stemmed)


def index(directory: str | None = None, *, stemmed: bool = False) -> Index:
    return _index(directory or os.environ.get(ENV_DIR, DEFAULT_DIR), stemmed)


def reload() -> None:
    _index.cache_clear()


def _is_worked_example(explanation: str) -> bool:
    """True when the explanation is a computation rather than a statement."""
    return len(re.findall(r"[0-9٠-٩]+", explanation)) >= 3


_QUOTED = re.compile(r"«([^»]{4,120})»")


def _verse_match(question: str, passage: dict[str, Any]) -> bool:
    """True when the question names the very phrase the item is about.

    Every tafsir item talks about «الآية» and «المعنى», so a rare-word match
    cannot tell one verse from the next: a question about «الذاريات» was
    answered from the page on «فالجاريات يسرا». So a tafsir item is a source
    only when it is built around a quoted phrase and the question contains
    that phrase. An item that names no phrase cannot be checked against the
    question, and an unchecked tafsir answer is the kind of wrong answer that
    cites a page and still misleads him.
    """
    asked = normalise(question)
    keyword = normalise(str(passage.get("keyword") or ""))
    if keyword and keyword in asked:
        return True
    ayah = str(passage.get("ayah_key") or "").strip()
    if ayah and ayah in question:
        return True
    return any(normalise(q) in asked for q in _QUOTED.findall(passage["explanation"]))


def search(question: str, *, limit: int = RESULTS_LIMIT, directory: str | None = None) -> list[Hit]:
    """Bank items that answer this question, best first.

    Ranking is BM25, but a passage is only accepted when it covers enough of
    the question's *rare* words. Rarity is measured inside the banks, so the
    rule holds whatever their size. This is what stops «قانون» alone from
    matching a page about the electron microscope: a common word carries no
    weight, and a question whose only word is common finds nothing.

    When the words as written match nothing, the same question is tried once
    more against a stemmed index: a student's «الأضحية» and the book's
    «الأضاحي» are the same word with a different ending. The exact index is
    always asked first, so the second pass can only add answers, never change
    one that already matched.
    """
    store = index(directory)
    if not store.count:
        return []
    hits = _search(question, store, tokens, limit)
    if hits:
        return hits
    return _search(question, index(directory, stemmed=True), _stemmed_tokens, limit)


def _search(
    question: str,
    store: Index,
    term_fn: Callable[[str], list[str]],
    limit: int,
) -> list[Hit]:
    """One pass of the ranking over one index."""
    if not store.count:
        return []
    asked_tokens = set(term_fn(question))
    # Whole words only, and never a short word: «آية» normalises to the same
    # letters as «إيه», which matched every question ever asked.
    keyword_pids = [
        pid
        for kw, pid in store.keywords.items()
        if len(kw) >= 4 and set(term_fn(kw)) and set(term_fn(kw)) <= asked_tokens
    ]
    wanted = [t for t in dict.fromkeys(term_fn(question))]
    if not wanted and not keyword_pids:
        return []
    ceiling = max(1, int(store.count * COMMON_TERM_SHARE))
    rare = [t for t in wanted if 0 < len(store.postings.get(t, ())) <= ceiling]
    if len(rare) < MIN_SHARED_TOKENS and not keyword_pids:
        # One rare word may stand alone. A word that appears in a large share
        # of the banks is not distinctive enough to answer anything by itself.
        alone = len(rare) == 1 and len(store.postings[rare[0]]) <= max(
            1, int(store.count * RARE_ALONE_SHARE)
        )
        if not alone:
            return []
    need = (
        1
        if len(rare) == 1
        else max(MIN_SHARED_TOKENS, math.ceil(len(rare) * COVERAGE))
    )
    average = sum(p["length"] for p in store.passages) / store.count
    scores: Counter = Counter()
    covered: Counter = Counter()
    for term in rare:
        ids = store.postings[term]
        idf = math.log(1 + (store.count - len(ids) + 0.5) / (len(ids) + 0.5))
        for pid in ids:
            passage = store.passages[pid]
            tf = passage["tf"].get(term, 0)
            if not tf:
                continue
            length = passage["length"] or 1
            scores[pid] += idf * (tf * (BM25_K1 + 1)) / (
                tf + BM25_K1 * (1 - BM25_B + BM25_B * length / average)
            )
            covered[pid] += 1
    asks_for_numbers = bool(re.search(r"[0-9٠-٩]", question))
    asked_text = normalise(question)
    hits: list[Hit] = []
    for pid, score in scores.most_common(60):
        passage = store.passages[pid]
        keyword = normalise(str(passage.get("keyword") or ""))
        # An exact match on the item's own keyword (a surah's word) is
        # stronger evidence than any word statistic, so it does not have to
        # clear the coverage bar a two-word question can never reach.
        if not (keyword and keyword in asked_text) and covered[pid] < need:
            continue
        passage = store.passages[pid]
        # A worked example is arithmetic from its own numbers, so it answers
        # nothing else. It stays in the bank as practice; it just cannot be
        # the answer to a question that did not ask for a number.
        if not asks_for_numbers and _is_worked_example(passage["explanation"]):
            continue
        if passage["leaf"].startswith("tafsir") and not _verse_match(question, passage):
            continue
        hits.append(
            Hit(
                leaf=passage["leaf"],
                bank_name=passage["bank_name"],
                source=passage["source"],
                pages=passage["pages"],
                question=passage["question"],
                options=passage["options"],
                correct=passage["correct"],
                explanation=passage["explanation"],
                score=round(score, 3),
                computed=passage["computed"],
            )
        )
    # A keyword hit outranks any word statistic: the item names the very word
    # the question asks about.
    have = {hit.key for hit in hits}
    for pid in keyword_pids:
        passage = store.passages[pid]
        candidate = Hit(
            leaf=passage["leaf"],
            bank_name=passage["bank_name"],
            source=passage["source"],
            pages=passage["pages"],
            question=passage["question"],
            options=passage["options"],
            correct=passage["correct"],
            explanation=passage["explanation"],
            score=999.0,
            computed=passage["computed"],
        )
        if candidate.key not in have:
            hits.append(candidate)
            have.add(candidate.key)
    hits.sort(key=lambda h: (h.score, -len(h.explanation)), reverse=True)
    if _asks_for_ruling(question):
        # Stable: definitions keep their own order, they only move below the
        # items that state a ruling.
        hits.sort(key=_is_definition)
    return hits[:limit]


# A question that asks for a ruling is not answered by a definition of the
# word. «إيه حد السرقة؟» ranks «السرقة لغة» first because the word «السرقة» is
# in both, and the model then answers the definition instead of the penalty.
# Measured: telling the model to check what the question wants cost two right
# answers elsewhere, so the fix is here, in the order, and costs no call.
RULING_TERMS = (
    "حد", "حكم", "شرط", "كفاره", "ديه", "عقوبه",
    "حدود", "احكام", "شروط", "كفارات", "ديات", "عقوبات",
    "يجوز", "حرام", "واجب", "نصاب", "مقدار", "جزاء", "اركان", "ركن",
)
DEFINITION_TERMS = ("لغه", "تعريف", "معني", "اشتقاق", "تسميه", "المراد", "المقصود")


def _asks_for_ruling(question: str) -> bool:
    # Whole words off the normalised text, not `tokens`: that drops anything
    # shorter than three letters, and «حد» is two.
    asked = set(normalise(question).split())
    return any(term in asked or ("ال" + term) in asked for term in RULING_TERMS)


def _is_definition(hit: "Hit") -> bool:
    own = set(tokens(hit.question))
    return any(term in own for term in DEFINITION_TERMS)


RERANK_LIMIT = 8

VERIFY_PROMPT = """عندي سؤال من طالب، وبند من بنك أسئلة الكتب.

السؤال: {question}

البند: سؤال البند: {asked}
إجابته: {answer}

هل البند ده بيجاوب السؤال ده نفسه؟ اكتب «نعم» أو «لا» وبس.
البند اللي بيشرح فكرة قريبة، أو بيعرض مثال أو تمرين مختلف، أو عن آية أو موضوع تاني، إجابته «لا»."""

async def answer(
    question: str,
    ask: Callable[[str], Awaitable[str]],
    *,
    directory: str | None = None,
) -> str | None:
    """The composed reply when a bank item really answers this question.

    Each candidate is put to the model as one yes/no question, in rank order,
    and the first «نعم» wins. Never "which of these": a choice among eight came
    back different from one run to the next on the same input, and an answer
    that changes between runs is worse than a refusal. A fixed order and a
    yes/no keeps the same question on the same banks giving the same reply.

    Looking past the first candidate matters: «إيه كفارة اليمين؟» ranks «المكفر
    في كفارة اليمين» first, which is a different question, and «صفة كفارة
    اليمين» second, which is the answer. The check refuses the first and then
    reads the second.
    """
    hit = await answer_hit(question, ask, directory=directory)
    return compose(hit) if hit is not None else None


async def answer_hit(
    question: str,
    ask: Callable[[str], Awaitable[str]],
    *,
    directory: str | None = None,
    search_question: str | None = None,
) -> "Hit | None":
    """The bank item that answers this question, or None.

    `answer` is this plus `compose`; the item itself is returned here because
    a caller that keeps a per-student memory needs the item's bank to know
    which topic was just answered.
    """
    # `search_question` is what finds candidates when the question on its own
    # is too short to retrieve anything («وإيه الدليل؟»). The yes/no check
    # below always reads the question the student actually typed, so an
    # expanded search can never make an unrelated item count as an answer.
    hits = search(search_question or question, limit=RERANK_LIMIT, directory=directory)
    if not hits:
        return None
    # No query expansion: it was measured at 2 of 8 with it and 2 of 8
    # without, so it bought nothing and cost one model call per question.
    for best in hits[:VERIFY_CANDIDATES]:
        verdict = (await ask(
            VERIFY_PROMPT.format(
                question=question.strip(),
                asked=best.question.strip(),
                answer=best.explanation.strip()[:500],
            )
        ) or "").strip()
        if _said_yes(verdict):
            return best
    return None


def _said_yes(verdict: str) -> bool:
    """Only a plain «نعم» counts. Anything else is a refusal."""
    cleaned = verdict.strip().strip(" .۔،:()[]\n\t«»")
    return cleaned in ("نعم", "نعم.", "yes", "Yes")


ANSWER_COVERED = 0.7


def _share_of(needle: str, haystack: str) -> float:
    """How much of `needle`'s wording already appears in `haystack`."""
    wanted = tokens(needle)
    if not wanted:
        return 1.0
    present = set(tokens(haystack))
    return sum(1 for token in wanted if token in present) / len(wanted)


def compose(hit: Hit) -> str:
    """The reply for one hit: the bank's own words, then where they came from."""
    body = hit.explanation.strip()
    answer = hit.answer_text.strip()
    # The right option is only worth printing when the explanation does not
    # already say it. An exact substring test failed on «ثقل الماء» against
    # «ثقل من الماء», and the reply said the same thing twice.
    if answer and _share_of(answer, body) < ANSWER_COVERED:
        body = "%s\n%s" % (answer, body)
    # Many explanations already end with their own citation, e.g.
    # «(تيسير تفسير النسفي — جزء الذاريات، نص الكتاب ص٦)». Printing the meta
    # citation under it would name the source twice.
    already_cited = body.rstrip().endswith(")") and "ص" in body.rstrip()[-120:]
    if already_cited:
        if hit.computed:
            body = "%s\n(محسوبة على قواعد الكتاب، مش منقولة من إجابات مطبوعة)" % body
        return body
    tail = "(%s)" % hit.citation
    if hit.computed:
        tail = "(%s — محسوبة على قواعد الكتاب، مش منقولة من إجابات مطبوعة)" % hit.citation
    return "%s\n%s" % (body, tail)


def compose_short(hit: Hit) -> str:
    """The shortest honest reply: the answer itself, then where it came from.

    Used only when the student asked for a short reply. The answer line is
    the same one `compose` would give; what goes is the explanation around
    it. The citation stays. When there is no explanation to drop, the full
    reply is returned unchanged, so a short preference never lengthens a
    reply.
    """
    full = compose(hit)
    answer = hit.answer_text.strip()
    if not answer:
        return full
    lines = full.splitlines()
    tail = ""
    if len(lines) > 1 and lines[-1].strip().startswith("("):
        tail = lines[-1].strip()
    elif lines and lines[-1].rstrip().endswith(")") and "ص" in lines[-1][-120:]:
        # The explanation carried its own citation: keep that, drop the rest.
        start = lines[-1].rfind("(")
        if start >= 0:
            tail = lines[-1][start:].strip()
    short = "%s\n%s" % (answer, tail) if tail else answer
    return short if len(short) < len(full) else full
