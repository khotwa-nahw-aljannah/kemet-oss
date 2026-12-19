# الخطوة دي بتختار أداة من القايمة قبل التنفيذ، ومابتشغّلش أي حاجة — القرار بيتقاس الأول (١٩ ديسمبر ٢٠٢٦).

import hashlib
import logging

from sqlalchemy import text

from app.brain.client import ChatMessage

logger = logging.getLogger(__name__)

PROMPT = (
    "أنت مساعد يختار أداة. سأعطيك قائمة بأدوات مرقمة (الاسم ووصف مختصر). "
    "إذا كان السؤال يحتاج وضوحًا إلى أداة، أجب باسم أداة واحدة فقط. "
    "وإذا كان بإمكانك الإجابة من معرفتك، أجب NONE. "
    "لا تشرح، لا تعطي وسائط، سطر واحد فقط."
)


def catalogue_lines(tools) -> str:
    try:
        lines = []
        for index, tool in enumerate(tools, start=1):
            if index > 40:
                break
            name = getattr(tool, "name", "")
            description = getattr(tool, "description", "")
            lines.append(f"{index}. {name} - {description}")
        return "\n".join(lines)
    except Exception:
        return ""


def parse_choice(answer: str, valid_names: set[str]) -> str | None:
    try:
        text = (answer or "").strip()
        if not text:
            return None
        if text.upper() == "NONE":
            return None
        # اسم الأداة نفسه فيه نقطة (time.now)، فمانقسّمش على النقطة:
        # التقسيم كان بيحوّل web.search لـ«web search» ومحدش بيتطابق.
        if text in valid_names:
            return text
        for token in text.replace(",", " ").replace("،", " ").split():
            cleaned = token.strip(" .:;\"'()[]")
            if cleaned in valid_names:
                return cleaned
        return None
    except Exception:
        return None


async def choose(client, question: str, tools) -> str | None:
    try:
        catalogue = catalogue_lines(tools)
        valid_names = {t.name for t in tools}
        response = await client.complete([
            ChatMessage(role="system", content=PROMPT),
            ChatMessage(role="user", content=f"السؤال: {question}\n\nالأدوات:\n{catalogue}"),
        ])
        answer = getattr(response, "content", response)
        return parse_choice(str(answer), valid_names)
    except Exception:
        return None


def sampled(question: str, every: int = 5) -> bool:
    digest = hashlib.sha256(question.strip().encode()).hexdigest()
    return int(digest, 16) % max(1, every) == 0


SCHEMA = (
    """CREATE TABLE IF NOT EXISTS public.kemet_tool_choice_shadow (
        id bigserial PRIMARY KEY,
        owner_id text NOT NULL,
        question_key text NOT NULL,
        picked text,
        heuristic text,
        provider text NOT NULL DEFAULT '',
        created_at timestamptz NOT NULL DEFAULT now()
    )""",
    """CREATE INDEX IF NOT EXISTS kemet_tool_choice_shadow_created
        ON public.kemet_tool_choice_shadow (created_at DESC)""",
)


async def ensure_table(session) -> None:
    """Create the shadow table and index; never raises."""
    try:
        for stmt in SCHEMA:
            await session.execute(text(stmt))
        await session.commit()
    except Exception as exc:
        try:
            await session.rollback()
        except Exception:
            pass
        logger.exception("tool_choice.ensure_table failed: %s", type(exc).__name__)


async def record(session, *, owner_id, question: str, picked, heuristic, provider) -> None:
    """Persist the shadow choice. The question text itself is never stored, only its key, so the measurement stays a measurement and not an archive of questions."""
    # السؤال نفسه مايتخزنش، مفتاحه بس، عشان القياس مايبقاش أرشيف أسئلة.
    try:
        question_key = hashlib.sha256(question.strip().encode()).hexdigest()
        await session.execute(
            text(
                "INSERT INTO public.kemet_tool_choice_shadow "
                "(owner_id, question_key, picked, heuristic, provider) "
                "VALUES (:owner_id, :question_key, :picked, :heuristic, :provider)"
            ),
            {
                "owner_id": owner_id,
                "question_key": question_key,
                "picked": picked,
                "heuristic": heuristic,
                "provider": provider,
            },
        )
        await session.commit()
    except Exception as exc:
        try:
            await session.rollback()
        except Exception:
            pass
        logger.exception("tool_choice.record failed: %s", type(exc).__name__)
