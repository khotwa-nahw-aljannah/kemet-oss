"""The pages a search returned, written down so a ranking can be judged.

`sourcing.rank()` decides which page answers a question. Until this module
existed nothing kept the pages it chose between: the candidate set lived for one
turn and was gone, so a change to the ranking could only be tested against pages
someone invented. This keeps the candidates.

It is a record, not a decision. Nothing here changes what a reply says, and the
caller treats a failed write as nothing more than a log line: a measurement must
never cost an answer.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Mapping
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# How many candidates one question keeps: enough to compare a ranking against
# what the search really returned, small enough that the table stays a record
# and not a copy of the web.
CANDIDATES_PER_QUESTION = 20


async def record(
    session: AsyncSession,
    *,
    owner_id: UUID,
    question: str,
    results: Iterable[Mapping[str, Any]],
    accepted: Iterable[Any] = (),
    provider: str = "",
) -> int:
    """Keep the candidates this search returned. Returns how many were written."""
    asked = (question or "").strip()
    rows = [item for item in results if str(item.get("url") or "").strip()]
    if not asked or not rows:
        return 0

    by_url = {str(getattr(source, "url", "") or ""): source for source in accepted}
    written = 0
    for item in rows:
        url = str(item.get("url") or "").strip()
        source = by_url.get(url)
        await session.execute(
            text(
                """
                INSERT INTO public.kemet_search_candidates
                    (owner_id, question, url, title, snippet, provider, sentence, accepted)
                VALUES
                    (:owner_id, :question, :url, :title, :snippet, :provider, :sentence, :accepted)
                """
            ),
            {
                "owner_id": owner_id,
                "question": asked,
                "url": url,
                "title": str(item.get("title") or "")[:500],
                "snippet": str(item.get("snippet") or "")[:2000],
                "provider": (provider or "")[:120],
                "sentence": str(getattr(source, "sentence", "") or "")[:2000],
                "accepted": source is not None,
            },
        )
        written += 1

    await _prune(session, owner_id=owner_id, question=asked)
    return written


async def _prune(session: AsyncSession, *, owner_id: UUID, question: str) -> None:
    """Keep the newest few candidates for this question, drop the rest."""
    await session.execute(
        text(
            """
            DELETE FROM public.kemet_search_candidates
            WHERE owner_id = :owner_id
              AND question = :question
              AND id NOT IN (
                  SELECT id FROM public.kemet_search_candidates
                  WHERE owner_id = :owner_id AND question = :question
                  ORDER BY id DESC
                  LIMIT :keep
              )
            """
        ),
        {
            "owner_id": owner_id,
            "question": question,
            "keep": CANDIDATES_PER_QUESTION,
        },
    )
