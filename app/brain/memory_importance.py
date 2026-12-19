# الذاكرة الطويلة: فكرة MetaGPT (MIT). الأهمية المجهولة تُحفظ دائمًا، فلا نُفقد أي معلومة.
import os

from app.brain.client import ChatMessage

MIN_IMPORTANCE = int(os.environ.get("KEMET_MEMORY_MIN_IMPORTANCE", "6") or 6)
# الحقيقة التافهة بتزحم الذاكرة وبتشوّش الاسترجاع.

PROMPT = (
    "قيّم كل معلومة مرقّمة من 1 إلى 10 بحسب أهميتها الدائمة عن المالك بعد شهر: "
    "10 = هوية، صحة، عائلة، مرحلة دراسية، خطوات دائمة؛ 1 = مزاج عابر، نكتة، صغير."
    "أعِد رقمًا واحدًا فقط في كل سطر بنفس الترتيب، ولا تُضف شيئًا آخر."
)


def parse_scores(answer: str, expected: int) -> list[int | None]:
    try:
        scores: list[int | None] = []
        for line in (answer or "").splitlines():
            for token in line.replace(",", " ").split():
                try:
                    value = int(token)
                except ValueError:
                    continue
                if 1 <= value <= 10:
                    scores.append(value)
                break
        return (scores + [None] * expected)[:expected]
    except Exception:
        return [None] * expected


async def score(client, facts: list[str]) -> list[int | None]:
    if not facts:
        return []
    numbered = "\n".join(f"{i}. {fact}" for i, fact in enumerate(facts, start=1))
    try:
        answer = await client.complete(
            [
                ChatMessage(role="system", content=PROMPT),
                ChatMessage(role="user", content=numbered),
            ]
        )
        return parse_scores(answer, len(facts))
    except Exception:
        return [None] * len(facts)


def keep(value: int | None) -> bool:
    return True if value is None else value >= MIN_IMPORTANCE
