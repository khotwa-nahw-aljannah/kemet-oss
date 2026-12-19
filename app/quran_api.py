"""Surah resolution for the music app.

One route, one job: turn «شغّل سورة الرحمن بصوت الحصري» into the numbers and
codes a player needs to start that recitation.

It is deliberately not part of the assistant's conversation API. It holds no
memory, answers with a fixed shape, and is reachable with an app key rather
than the owner's session, so a player on a phone can reach nothing else KEMET
does.

No model is involved. The surah catalogue is a table of 114 names and the
reciters come from mp3quran's own list; running both the names and the request
through the same Arabic normaliser makes «الرحمن», «الرحمان» and «سورة الرحمن»
the same string, which is the whole of what this route has to understand.
"""

from __future__ import annotations

import hmac
import re
import time
import unicodedata
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

import logging

from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/quran", tags=["Quran"])

# The 114 surahs, normalised at import time (see _norm) so matching never has to
# re-derive them.
SURAHS: tuple[tuple[int, str], ...] = (
    (1, "الفاتحه"),
    (2, "البقره"),
    (3, "ال عمران"),
    (4, "النساء"),
    (5, "المايده"),
    (6, "الانعام"),
    (7, "الاعراف"),
    (8, "الانفال"),
    (9, "التوبه"),
    (10, "يونس"),
    (11, "هود"),
    (12, "يوسف"),
    (13, "الرعد"),
    (14, "ابراهيم"),
    (15, "الحجر"),
    (16, "النحل"),
    (17, "الاسراء"),
    (18, "الكهف"),
    (19, "مريم"),
    (20, "طه"),
    (21, "الانبياء"),
    (22, "الحج"),
    (23, "المومنون"),
    (24, "النور"),
    (25, "الفرقان"),
    (26, "الشعراء"),
    (27, "النمل"),
    (28, "القصص"),
    (29, "العنكبوت"),
    (30, "الروم"),
    (31, "لقمان"),
    (32, "السجده"),
    (33, "الاحزاب"),
    (34, "سبا"),
    (35, "فاطر"),
    (36, "يس"),
    (37, "الصافات"),
    (38, "ص"),
    (39, "الزمر"),
    (40, "غافر"),
    (41, "فصلت"),
    (42, "الشوري"),
    (43, "الزخرف"),
    (44, "الدخان"),
    (45, "الجاثيه"),
    (46, "الاحقاف"),
    (47, "محمد"),
    (48, "الفتح"),
    (49, "الحجرات"),
    (50, "ق"),
    (51, "الذاريات"),
    (52, "الطور"),
    (53, "النجم"),
    (54, "القمر"),
    (55, "الرحمن"),
    (56, "الواقعه"),
    (57, "الحديد"),
    (58, "المجادله"),
    (59, "الحشر"),
    (60, "الممتحنه"),
    (61, "الصف"),
    (62, "الجمعه"),
    (63, "المنافقون"),
    (64, "التغابن"),
    (65, "الطلاق"),
    (66, "التحريم"),
    (67, "الملك"),
    (68, "القلم"),
    (69, "الحاقه"),
    (70, "المعارج"),
    (71, "نوح"),
    (72, "الجن"),
    (73, "المزمل"),
    (74, "المدثر"),
    (75, "القيامه"),
    (76, "الانسان"),
    (77, "المرسلات"),
    (78, "النبا"),
    (79, "النازعات"),
    (80, "عبس"),
    (81, "التكوير"),
    (82, "الانفطار"),
    (83, "المطففين"),
    (84, "الانشقاق"),
    (85, "البروج"),
    (86, "الطارق"),
    (87, "الاعلي"),
    (88, "الغاشيه"),
    (89, "الفجر"),
    (90, "البلد"),
    (91, "الشمس"),
    (92, "الليل"),
    (93, "الضحي"),
    (94, "الشرح"),
    (95, "التين"),
    (96, "العلق"),
    (97, "القدر"),
    (98, "البينه"),
    (99, "الزلزله"),
    (100, "العاديات"),
    (101, "القارعه"),
    (102, "التكاثر"),
    (103, "العصر"),
    (104, "الهمزه"),
    (105, "الفيل"),
    (106, "قريش"),
    (107, "الماعون"),
    (108, "الكوثر"),
    (109, "الكافرون"),
    (110, "النصر"),
    (111, "المسد"),
    (112, "الاخلاص"),
    (113, "الفلق"),
    (114, "الناس"),
)

# Names a listener says that are not the name the catalogue stores.
SURAH_ALIASES: dict[str, int] = {
    "براءه": 9,
    "بني اسراييل": 17,
    "الدهر": 76,
    "الانشراح": 94,
    "لم يكن": 98,
    "التوحيد": 112,
    "فاتحه الكتاب": 1,
    "الرحمان": 55,
}

MAX_TEXT_CHARS = 200
RECITERS_TTL_SECONDS = 24 * 60 * 60
RECITERS_URL = "https://www.mp3quran.net/api/v3/reciters?language=ar"
HITS_PER_MINUTE = 30


class ResolveRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)


class ResolveResponse(BaseModel):
    action: str
    surah: int | None = None
    surah_name: str | None = None
    reciter_code: str | None = None
    reciter_name: str | None = None
    audio_url: str | None = None
    confidence: float = 0.0
    reason: str | None = None


def _norm(value: str) -> str:
    """Fold Arabic to a form two spellings of the same name share.

    Diacritics, tatweel and the Quranic marks go; every alef form becomes a
    bare alef, alef maqsura becomes yaa, taa marbuta becomes haa; the word
    «سورة» is dropped because a request may or may not name it.
    """
    text = unicodedata.normalize("NFKD", value)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]", "", text)
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي"), ("ة", "ه")):
        text = text.replace(source, target)
    text = text.replace("سوره", " ").replace("سورة", " ")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


_NORMALISED_SURAHS: tuple[tuple[int, str], ...] = tuple((n, _norm(name)) for n, name in SURAHS)


# ── Reciter catalogue ───────────────────────────────────────────────────────

_reciters: list[dict[str, Any]] = []
_reciters_at: float = 0.0


async def _load_reciters() -> list[dict[str, Any]]:
    """mp3quran's reciter list, fetched at most once a day.

    Failure is not fatal: without it a request still resolves the surah, and
    the player uses whichever reciter it already has selected.
    """
    global _reciters, _reciters_at
    if _reciters and time.time() - _reciters_at < RECITERS_TTL_SECONDS:
        return _reciters
    try:
        # mp3quran answers the bare host with a 301 to www; httpx does not
        # follow redirects unless told to, and the list came back empty.
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            response = await client.get(RECITERS_URL)
            response.raise_for_status()
            payload = response.json()
    except Exception:
        return _reciters

    loaded: list[dict[str, Any]] = []
    for reciter in payload.get("reciters", []):
        name = str(reciter.get("name") or "").strip()
        if not name:
            continue
        moshafs = []
        for moshaf in reciter.get("moshaf") or []:
            server = str(moshaf.get("server") or "").strip()
            if not server:
                continue
            covered = {
                int(part)
                for part in str(moshaf.get("surah_list") or "").split(",")
                if part.strip().isdigit()
            }
            moshafs.append(
                {
                    "server": server if server.endswith("/") else server + "/",
                    "surahs": covered,
                    "name": str(moshaf.get("name") or ""),
                }
            )
        if not moshafs:
            continue
        normalised = _norm(name)
        words = normalised.split()
        keys = {normalised}
        if len(words) >= 2:
            # Both halves of a two-part name: «عبد الباسط» is how a student
            # names «عبد الباسط عبد الصمد», and the last two words alone
            # never matched it.
            keys.add(" ".join(words[:2]))
            keys.add(" ".join(words[-2:]))
        if words:
            keys.add(words[-1])
            # A catalogue entry written as one joined word («عبدالباسط») is
            # named by a student with just that first word.
            keys.add(words[0])
        loaded.append(
            {
                "name": name,
                "code": str(reciter.get("id") or ""),
                "keys": {k for k in keys if len(k) >= 4},
                # mp3quran writes some names joined («عبدالباسط عبدالصمد») and a
                # student writes them apart («عبد الباسط»), so the same name is
                # kept in a space-free form as well.
                "compact": {k.replace(" ", "") for k in keys if len(k.replace(" ", "")) >= 6},
                "moshafs": moshafs,
            }
        )
    if loaded:
        # A key two reciters share decides nothing, so it is not a key.
        shared: dict[str, int] = {}
        for reciter in loaded:
            for key in reciter["keys"]:
                shared[key] = shared.get(key, 0) + 1
        for reciter in loaded:
            reciter["keys"] = {k for k in reciter["keys"] if shared.get(k, 0) == 1}
        shared_compact: dict[str, int] = {}
        for reciter in loaded:
            for key in reciter["compact"]:
                shared_compact[key] = shared_compact.get(key, 0) + 1
        for reciter in loaded:
            reciter["compact"] = {
                k for k in reciter["compact"] if shared_compact.get(k, 0) == 1
            }
        _reciters = loaded
        _reciters_at = time.time()
    return _reciters


async def warm() -> int:
    """Load the reciter list at startup, so the first request is not the one
    that waits for mp3quran. Returns how many reciters are known."""
    reciters = await _load_reciters()
    logger.info("quran reciters loaded: %d", len(reciters))
    return len(reciters)


# ── Rate limiting ───────────────────────────────────────────────────────────

_hits: dict[str, list[float]] = {}


def _allowed(bucket: str) -> bool:
    now = time.time()
    window = [t for t in _hits.get(bucket, []) if now - t < 60.0]
    if len(window) >= HITS_PER_MINUTE:
        _hits[bucket] = window
        return False
    window.append(now)
    _hits[bucket] = window
    return True


async def require_app_key(request: Request) -> None:
    """The one credential this route accepts, and it opens nothing else."""
    expected = str(getattr(settings, "app_api_key", "") or "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="app_key_not_configured",
        )
    presented = (request.headers.get("x-kemet-app-key") or "").strip()
    if not presented or not hmac.compare_digest(presented, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid_app_key",
        )
    if not _allowed(presented[:8]):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too_many_requests",
        )


# ── Matching ────────────────────────────────────────────────────────────────


# Words that say what to do rather than what to play. Stripped before the
# surah is looked for, so «شغل يس» and «يس» are the same request.
_COMMAND_WORDS = {
    "شغل", "شغلي", "شغللي", "شغلها", "اقرا", "اقرالي", "قران", "القران",
    "سوره", "بصوت", "للشيخ", "الشيخ", "القاري", "تلاوه", "صوت",
    "لي", "من", "علي", "عايز", "عاوز", "اريد", "ابغي", "ابغا", "اسمع",
    "حمل", "كامله", "كامل",
}


def _strip_commands(text: str) -> str:
    return " ".join(word for word in text.split() if word not in _COMMAND_WORDS)


def _word_in(name: str, text: str) -> bool:
    return re.search(r"(?:^|\s)" + re.escape(name) + r"(?:\s|$)", text) is not None


def _match_surah(text: str) -> tuple[int, str] | None:
    """The surah the request names, after the command words are taken out.

    A one-letter name (ص، ق، ن) only counts when it is the whole request:
    matching it as a word would turn «ليس» into a request for Yaseen. Every
    longer name is matched on word boundaries, so «يس» is a surah but «ليس» is
    not.
    """
    stripped = _strip_commands(text)
    for number, name in _NORMALISED_SURAHS:
        if stripped == name:
            return (number, name)
    for alias, number in SURAH_ALIASES.items():
        if stripped == alias:
            return (number, alias)

    best: tuple[int, str] | None = None
    for number, name in _NORMALISED_SURAHS:
        if len(name) < 2:
            continue
        if _word_in(name, stripped) and (best is None or len(name) > len(best[1])):
            best = (number, name)
    if best is not None:
        return best
    for alias, number in SURAH_ALIASES.items():
        if _word_in(alias, stripped):
            return (number, alias)
    return None


def _match_reciter(text: str) -> tuple[dict[str, Any], str] | None:
    """The reciter whose name, or whose family name, the request contains.

    Word boundaries first. If nothing matches, the same names are tried with
    the spaces removed, which is what makes «عبد الباسط» find a catalogue
    entry written «عبدالباسط عبدالصمد».
    """
    best: tuple[dict[str, Any], str] | None = None
    best_len = 0
    for reciter in _reciters:
        for key in reciter["keys"]:
            if _word_in(key, text) and len(key) > best_len:
                best = (reciter, key)
                best_len = len(key)
    if best is not None:
        return best
    compact = text.replace(" ", "")
    for reciter in _reciters:
        for key in reciter.get("compact") or ():
            if key in compact and len(key) > best_len:
                best = (reciter, key)
                best_len = len(key)
    return best


def _audio_url(reciter: dict[str, Any], surah: int) -> str | None:
    for moshaf in reciter["moshafs"]:
        if surah in moshaf["surahs"]:
            return f"{moshaf['server']}{surah:03d}.mp3"
    return None


@router.post("/resolve", response_model=ResolveResponse)
async def resolve(
    body: ResolveRequest,
    request: Request,
    _: None = Depends(require_app_key),
) -> ResolveResponse:
    text = _norm(body.text)
    if not text:
        return ResolveResponse(action="unknown", reason="empty_text")

    # The reciter first: his name comes out of the string before the surah is
    # looked for, so a family name that happens to contain a surah's letters
    # cannot decide which surah was asked for.
    await _load_reciters()
    found = _match_reciter(text)
    reciter = None
    if found is not None:
        reciter, key = found
        text = _strip_commands(text.replace(key, " "))
    else:
        text = _strip_commands(text)

    surah = _match_surah(text)
    if surah is None:
        return ResolveResponse(action="unknown", reason="surah_not_found")

    number, matched_name = surah
    if reciter is None:
        # The surah is still an answer. The player picks its own reciter.
        return ResolveResponse(
            action="play",
            surah=number,
            surah_name=matched_name,
            confidence=0.6,
            reason="reciter_not_named",
        )

    url = _audio_url(reciter, number)
    return ResolveResponse(
        action="play",
        surah=number,
        surah_name=matched_name,
        reciter_code=reciter["code"],
        reciter_name=reciter["name"],
        audio_url=url,
        confidence=1.0 if url else 0.8,
        reason=None if url else "reciter_missing_surah",
    )
