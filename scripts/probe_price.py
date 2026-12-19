"""One price question, end to end, against the live internet.

No database, no model key: it runs the real search, reads the real pages,
keeps only the sentences that answer the question, and then shows what the
reply becomes for a given model answer (by default the exact text the live
build sent him).

    python scripts/probe_price.py
    python scripts/probe_price.py --model-text "some other model answer"

The final text is printed exactly as the code would send it, so a change to
the guard can be read off the output without deploying.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import web_search  # noqa: E402
from app.brain import grounding, sourcing  # noqa: E402

QUESTION = "بكام اشتراك يوتيوب بريميوم؟"
HIS_BAD_REPLY = (
    "اشتراك يوتيوب بريميوم بيبدأ تقريبًا من 7.99 دولار في الشهر. "
    "لو عايز تفاصيل أكتر أو عروض محلية، اسأل دار الإفتاء أو شوف الموقع الرسمي."
)


async def probe(question: str, model_text: str) -> dict:
    outcome = await web_search.search_outcome(
        question, extended=True, relevant=True
    )
    print(json.dumps({"status": outcome.status, "query": outcome.query,
                      "attempts": outcome.attempts, "providers": outcome.providers}, ensure_ascii=False))

    results = outcome.results
    for item in results:
        print(json.dumps({"title": item.get("title"), "url": item.get("url"),
                          "snippet": (item.get("snippet") or "")[:160]}, ensure_ascii=False))

    candidates = [
        {
            "text": item.get("snippet") or "",
            "url": item.get("url") or "",
            "context": item.get("title") or "",
            "origin": "snippet",
        }
        for item in results
    ]
    candidates.extend(await web_search.read_pages(results))

    accepted = sourcing.sources_that_answer(question, candidates)
    print(json.dumps({"candidates": len(candidates), "accepted": [
        {"sentence": item.sentence, "domain": item.domain, "origin": item.origin}
        for item in accepted
    ]}, ensure_ascii=False))

    # What the model said, then what the guard does with it. The last step
    # is the shipped decision function itself, so this output is the reply.

    reply = model_text
    number_sources = [question] + sourcing.sentences(accepted)
    cleaned, removed = grounding.strip_unsupported(reply, number_sources)
    reply = cleaned or grounding.HONEST_UNCERTAIN
    cleaned, removed_words = grounding.strip_unsupported_word_numbers(
        reply, number_sources
    )
    reply = cleaned or grounding.HONEST_UNCERTAIN
    reply, wrong_sources = sourcing.strip_foreign_sources(reply, accepted)
    reply, deflections = sourcing.strip_ask_someone_else(reply)

    from app.brain.drafting import _number_reply

    reply = _number_reply(reply, question, accepted, results)

    print(json.dumps({
        "model_text": model_text,
        "dropped_numbers": removed,
        "dropped_words": removed_words,
        "dropped_sources": wrong_sources,
        "dropped_deflections": len(deflections),
        "final_text": reply,
    }, ensure_ascii=False, indent=2))
    return {"accepted": accepted, "final": reply}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--question", default=QUESTION)
    parser.add_argument("--model-text", default=HIS_BAD_REPLY)
    args = parser.parse_args()
    asyncio.run(probe(args.question, args.model_text))


if __name__ == "__main__":
    main()
