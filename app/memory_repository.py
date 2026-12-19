from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession




# بنود الذاكرة بتتكرر بسهولة: نفس المعلومة بصياغة مختلفة شوية. فبنقارن
# النص بعد التطبيع وبنشوف التشابه، مش المساواة الحرفية.
SIMILAR_THRESHOLD = 0.86
_ALEF = "أإآا"
_ARABIC_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u06D6-\u06ED]")


def normalise_memory_text(value: str) -> str:
    """تطبيع عربي: تشكيل، همزات، تاء مربوطة، ياء، مسافات، وعلامات ترقيم."""
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = _ARABIC_DIACRITICS.sub("", text)
    for letter in _ALEF:
        text = text.replace(letter, "ا")
    text = text.replace("ى", "ي").replace("ة", "ه").replace("ـ", "")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split()).lower()


def memory_similarity(first: str, second: str) -> float:
    a, b = normalise_memory_text(first), normalise_memory_text(second)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    a_tokens, b_tokens = a.split(), b.split()
    # "بيحب الفيزياء" و"بيحب مادة الفيزياء": كل كلمات الأولى جوّه التانية،
    # فده نفس البند مش بند جديد.
    if len(a_tokens) >= 2 and len(b_tokens) >= 2 and (
            set(a_tokens) <= set(b_tokens) or set(b_tokens) <= set(a_tokens)):
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


class MemoryRepositoryError(Exception):
    pass


class MemoryNotFound(MemoryRepositoryError):
    pass


class MemoryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _item(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "owner_id": row["owner_id"],
            "memory_type": row["memory_type"],
            "content": row["content"],
            "metadata": row["metadata"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "archived_at": row["archived_at"],
            "deleted_at": row["deleted_at"],
        }

    async def create(
        self,
        *,
        owner_id: UUID,
        memory_type: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        memory_type = memory_type.strip()
        content = content.strip()

        if not memory_type or not content:
            raise ValueError("memory_type and content are required.")

        # حقيقة عن السنة الدراسية أو المسار بتتأكد من مصدرنا قبل التخزين.
        from app import memory_facts

        conflict = memory_facts.conflicting_claim(content)
        if conflict:
            raise MemoryRepositoryError(conflict)

        # نفس المعلومة موجودة؟ بنرجّعها بدل ما نكرّرها.
        existing = await self.find_similar(
            owner_id=owner_id, memory_type=memory_type, content=content
        )
        if existing is not None:
            return {**existing, "deduped": True}

        meta = dict(metadata or {})
        meta.setdefault("source", "chat")
        meta.setdefault("said_at", None)

        result = await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_memory_items (
                    id,
                    owner_id,
                    memory_type,
                    content,
                    metadata,
                    created_at,
                    updated_at
                )
                VALUES (
                    :id,
                    :owner_id,
                    :memory_type,
                    :content,
                    CAST(:metadata AS jsonb),
                    NOW(),
                    NOW()
                )
                RETURNING *
                """
            ),
            {
                "id": uuid4(),
                "owner_id": owner_id,
                "memory_type": memory_type,
                "content": content,
                "metadata": __import__("json").dumps(meta),
            },
        )

        row = result.mappings().one()
        await self.session.commit()
        return self._item(row)

    async def find_similar(
        self,
        *,
        owner_id: UUID,
        memory_type: str,
        content: str,
        threshold: float = SIMILAR_THRESHOLD,
    ) -> dict[str, Any] | None:
        """أقرب بند موجود لنفس المعلومة (تشابه نصّي، مش مساواة حرفية)."""
        rows = await self.list(owner_id=owner_id, memory_type=memory_type, limit=200)
        best: dict[str, Any] | None = None
        best_score = 0.0
        for row in rows:
            score = memory_similarity(row["content"], content)
            if score >= threshold and score > best_score:
                best, best_score = row, score
        return best

    async def merge_duplicates(self, *, owner_id: UUID) -> int:
        """بيدمج البنود المكررة: بيفضل الأقدم تاريخًا والباقي بيتشال.

        بيرجّع عدد البنود اللي اتشالت. الترتيب بالأقدم عشان الذاكرة تفضل
        حاكية إن المعلومة كانت معروفة من وقتها.
        """
        rows = await self.list(owner_id=owner_id, limit=200)
        rows.sort(key=lambda row: row["created_at"])
        kept: list[dict[str, Any]] = []
        removed = 0
        for row in rows:
            duplicate = None
            for kept_row in kept:
                if (kept_row["memory_type"] == row["memory_type"]
                        and memory_similarity(kept_row["content"], row["content"])
                        >= SIMILAR_THRESHOLD):
                    duplicate = kept_row
                    break
            if duplicate is None:
                kept.append(row)
                continue
            await self.delete(owner_id=owner_id, memory_id=row["id"])
            removed += 1
        return removed

    async def get(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
        include_archived: bool = False,
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                """
                SELECT *
                FROM public.kemet_memory_items
                WHERE id = :memory_id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                  AND (
                      :include_archived
                      OR archived_at IS NULL
                  )
                LIMIT 1
                """
            ),
            {
                "owner_id": owner_id,
                "memory_id": memory_id,
                "include_archived": include_archived,
            },
        )

        row = result.mappings().first()
        return self._item(row) if row else None

    async def list(
        self,
        *,
        owner_id: UUID,
        memory_type: str | None = None,
        include_archived: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = [
            "owner_id = :owner_id",
            "deleted_at IS NULL",
        ]
        params: dict[str, Any] = {
            "owner_id": owner_id,
            "include_archived": include_archived,
            "limit": max(1, min(limit, 200)),
            "offset": max(0, offset),
        }

        if not include_archived:
            clauses.append("archived_at IS NULL")

        if memory_type:
            clauses.append("memory_type = :memory_type")
            params["memory_type"] = memory_type.strip()

        result = await self.session.execute(
            text(
                f"""
                SELECT *
                FROM public.kemet_memory_items
                WHERE {" AND ".join(clauses)}
                ORDER BY updated_at DESC, id DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            params,
        )

        return [self._item(row) for row in result.mappings().all()]

    async def search(
        self,
        *,
        owner_id: UUID,
        query: str = "",
        limit: int = 10,
        memory_types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Find the memory rows worth putting in front of a draft.

        Text search only, on purpose: no embeddings, no second service, no
        paid API. A substring match keeps Arabic working (PostgreSQL has no
        Arabic stemming in the simple configuration) and the tsvector check
        catches whole words, so both "مذاكرة" and a fragment of it hit.
        Rows that match both ways sort first, then the newest wins.
        """
        import re

        query = (query or "").strip()
        safe_limit = max(1, min(int(limit), 100))

        # Whole sentences never match as one substring, so split into words.
        # A row scores one point per word it contains (substring, so Arabic
        # prefixes like "ال" and "ب" still hit). With no usable word, the
        # newest rows come back.
        tokens: list[str] = []
        for word in re.findall(r"\w+", query, flags=re.UNICODE):
            if len(word) >= 3 and word not in tokens:
                tokens.append(word)
        # Arabic glues prefixes on ("للفيزياء" vs "فيزياء"), so also try
        # each word with a leading لل / ال / و / ب / ل / ف removed.
        for word in list(tokens):
            for prefix in ("وال", "لل", "بال", "ال", "و", "ب", "ل", "ف"):
                if word.startswith(prefix) and len(word) - len(prefix) >= 3:
                    stripped = word[len(prefix):]
                    if stripped not in tokens:
                        tokens.append(stripped)
                    break
        # لاحقة الضمير بتمنع المطابقة: «مدرستي» مش بتطابق «المدرسة»،
        # و«امتحاناتي» مش بتطابق «الامتحانات». بنزوّد الجذر بعد شيل اللاحقة
        # كمان، بشرط مايقلش عن ٤ حروف عشان الكلمة ماتبقاش مطابقة لأي حاجة.
        # (١٩ ديسمبر ٢٠٢٦ — كلام قديم محفوظ كان الرد عليه «مفيش حاجة محفوظة».)
        for word in list(tokens):
            for suffix in ("اتي", "تها", "تهم", "هم", "ها", "نا", "كم", "كن",
                           "تي", "تك", "ات", "ين", "ون", "ية", "ة", "ي", "ك", "ه"):
                if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                    stem = word[: -len(suffix)]
                    if stem not in tokens:
                        tokens.append(stem)
                    break
        tokens = tokens[:16]

        params: dict[str, Any] = {
            "owner_id": owner_id,
            "memory_types": memory_types,
            "limit": safe_limit,
        }
        score_parts = []
        for i, word in enumerate(tokens):
            params[f"t{i}"] = f"%{word}%"
            score_parts.append(
                f"CASE WHEN content ILIKE :t{i} THEN 1 ELSE 0 END"
            )
        score_sql = " + ".join(score_parts) if score_parts else "0"
        match_sql = f"AND ({score_sql}) > 0" if score_parts else ""

        result = await self.session.execute(
            text(
                f"""
                SELECT *
                FROM (
                    SELECT *, ({score_sql}) AS match_score
                    FROM public.kemet_memory_items
                    WHERE owner_id = :owner_id
                      AND deleted_at IS NULL
                      AND archived_at IS NULL
                      {match_sql}
                      AND (
                            CAST(:memory_types AS text[]) IS NULL
                            OR memory_type = ANY(
                                CAST(:memory_types AS text[])
                            )
                      )
                ) AS matched
                ORDER BY match_score DESC, updated_at DESC, id DESC
                LIMIT :limit
                """
            ),
            params,
        )

        return [self._item(row) for row in result.mappings().all()]

    async def recent(
        self,
        *,
        owner_id: UUID,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """The newest memory rows, for a status screen with no query."""
        return await self.search(owner_id=owner_id, query="", limit=limit)

    async def update(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
        content: str | None = None,
        memory_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        if content is None and memory_type is None and metadata is None:
            raise ValueError("At least one field must be supplied.")

        if content is not None and not content.strip():
            raise ValueError("content cannot be empty.")

        if memory_type is not None and not memory_type.strip():
            raise ValueError("memory_type cannot be empty.")

        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_memory_items
                SET
                    content = COALESCE(:content, content),
                    memory_type = COALESCE(:memory_type, memory_type),
                    metadata = CASE
                        WHEN :metadata_present
                        THEN CAST(:metadata AS jsonb)
                        ELSE metadata
                    END,
                    updated_at = NOW()
                WHERE id = :memory_id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                RETURNING *
                """
            ),
            {
                "owner_id": owner_id,
                "memory_id": memory_id,
                "content": content.strip() if content is not None else None,
                "memory_type": (
                    memory_type.strip()
                    if memory_type is not None
                    else None
                ),
                "metadata_present": metadata is not None,
                "metadata": (
                    __import__("json").dumps(metadata)
                    if metadata is not None
                    else "{}"
                ),
            },
        )

        row = result.mappings().first()
        await self.session.commit()
        return self._item(row) if row else None

    async def archive(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_memory_items
                SET archived_at = NOW(), updated_at = NOW()
                WHERE id = :memory_id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                  AND archived_at IS NULL
                """
            ),
            {"owner_id": owner_id, "memory_id": memory_id},
        )
        await self.session.commit()
        return bool(result.rowcount)

    async def restore(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_memory_items
                SET archived_at = NULL, updated_at = NOW()
                WHERE id = :memory_id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                  AND archived_at IS NOT NULL
                """
            ),
            {"owner_id": owner_id, "memory_id": memory_id},
        )
        await self.session.commit()
        return bool(result.rowcount)

    async def delete(
        self,
        *,
        owner_id: UUID,
        memory_id: UUID,
    ) -> bool:
        result = await self.session.execute(
            text(
                """
                UPDATE public.kemet_memory_items
                SET deleted_at = NOW(), updated_at = NOW()
                WHERE id = :memory_id
                  AND owner_id = :owner_id
                  AND deleted_at IS NULL
                """
            ),
            {"owner_id": owner_id, "memory_id": memory_id},
        )
        await self.session.commit()
        return bool(result.rowcount)