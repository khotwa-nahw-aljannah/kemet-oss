"""جدول المنهج: المواد ← الفروع ← البنوك، مبني من فهرس بنك الأسئلة.

المصدر `data/curriculum-index.json` (٢٧ مادة · ١١٩ فرع · ١٦٩٧ بنك). البنوك
المكررة (`unmapped_banks`) مش منهج ومابتتحمّلش. الجدول مرجعي بس: مادة/فرع/بنك/
كلمات مفتاحية — مفيش أسئلة هنا.

الاستخدام: `seed()` عند الإقلاع (idempotent على `bank_key`)، و`match()` لمطابقة
سؤال ببنك واحد بأعلى تقاطع كلمات.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

import json
import os
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parent.parent.parent
INDEX_PATH = ROOT / "data" / "curriculum-index.json"
MIN_KEYWORD_HITS = 2


def index_path() -> Path:
    override = os.environ.get("KEMET_CURRICULUM_INDEX", "").strip()
    return Path(override) if override else INDEX_PATH


def _norm(value: str) -> str:
    from app.brain import repeat_detector

    return repeat_detector.normalise_arabic(str(value or ""))


def load_rows(path: Path | None = None) -> list[dict]:
    """كل صفوف المنهج من الفهرس. بيرفع `FileNotFoundError` لو الملف مش موجود."""
    data = json.loads(Path(path or index_path()).read_text(encoding="utf-8"))
    version = str(data.get("generated_at") or "")
    rows: list[dict] = []
    for subject in data.get("subjects") or []:
        subject_id = str(subject.get("id") or "").strip()
        subject_name = str(subject.get("name") or "").strip()
        if not subject_id or not subject_name:
            continue
        for branch in subject.get("branches") or []:
            branch_id = str(branch.get("id") or "").strip()
            branch_name = str(branch.get("name") or "").strip()
            track = str(branch.get("track") or "").strip()
            for bank in branch.get("banks") or []:
                key = str(bank.get("bank") or "").strip()
                if not key:
                    continue
                keywords = [_norm(k) for k in (bank.get("keywords") or []) if str(k).strip()]
                rows.append({
                    "subject_id": subject_id,
                    "subject_name": subject_name,
                    "branch_id": branch_id,
                    "branch_name": branch_name,
                    "track": track,
                    "bank_key": key,
                    "bank_name": str(bank.get("name") or "").strip(),
                    "questions": int(bank.get("questions") or 0),
                    "keywords": sorted(set(keywords)),
                    "source_version": version,
                })
    return rows


def counts(rows: list[dict] | None = None) -> dict:
    """أرقام التغطية من الفهرس نفسه (بلا قاعدة بيانات)."""
    rows = load_rows() if rows is None else rows
    return {
        "subjects": len({r["subject_id"] for r in rows}),
        "branches": len({(r["subject_id"], r["branch_id"]) for r in rows}),
        "banks": len(rows),
        "questions": sum(r["questions"] for r in rows),
    }


async def seed(session, path: Path | None = None) -> int:
    """تحميل الفهرس في الجدول. idempotent — التكرار بيحدّث نفس الصف."""
    rows = load_rows(path)
    if not rows:
        return 0
    statement = text(
        """
        INSERT INTO public.kemet_curriculum
            (subject_id, subject_name, branch_id, branch_name, track,
             bank_key, bank_name, questions, keywords, source_version)
        VALUES
            (:subject_id, :subject_name, :branch_id, :branch_name, :track,
             :bank_key, :bank_name, :questions, :keywords, :source_version)
        ON CONFLICT (bank_key) DO UPDATE SET
            subject_id = EXCLUDED.subject_id,
            subject_name = EXCLUDED.subject_name,
            branch_id = EXCLUDED.branch_id,
            branch_name = EXCLUDED.branch_name,
            track = EXCLUDED.track,
            bank_name = EXCLUDED.bank_name,
            questions = EXCLUDED.questions,
            keywords = EXCLUDED.keywords,
            source_version = EXCLUDED.source_version
        """
    )
    for row in rows:
        await session.execute(statement, row)
    await session.commit()
    return len(rows)


async def coverage(session) -> dict:
    """اللي محمّل فعلًا في الجدول (بعد الـseed)."""
    row = await session.execute(
        text(
            "SELECT count(*) AS banks, count(DISTINCT subject_id) AS subjects, "
            "count(DISTINCT (subject_id, branch_id)) AS branches, "
            "coalesce(sum(questions), 0) AS questions "
            "FROM public.kemet_curriculum"
        )
    )
    data = row.mappings().first() or {}
    return {key: int(data.get(key) or 0) for key in ("banks", "subjects", "branches", "questions")}


def match(question: str, rows: list[dict] | None = None,
          min_hits: int = MIN_KEYWORD_HITS) -> dict | None:
    """أقرب بنك لسؤال. `None` لو مفيش تطابق كافي — مفيش تخمين."""
    tokens = [t for t in _norm(question).split() if len(t) > 2]
    if not tokens:
        return None
    rows = load_rows() if rows is None else rows
    best = None
    for row in rows:
        keys = set(row["keywords"])
        hits = sum(1 for token in tokens if token in keys)
        if hits < min_hits:
            continue
        score = round(hits / len(tokens), 3)
        if best is None or (hits, score) > (best["hits"], best["score"]):
            best = {
                "subject_id": row["subject_id"],
                "subject_name": row["subject_name"],
                "branch_name": row["branch_name"],
                "bank_key": row["bank_key"],
                "bank_name": row["bank_name"],
                "hits": hits,
                "score": score,
            }
    return best


# ---------------------------------------------------------------- مقاطع البحث

DOC_PREFIX = "curriculum:"


def _all_subject_ids() -> tuple[str, ...]:
    """كل مواد الفهرس. (١٦ ديسمبر ٢٠٢٦: كان math بس، فسؤال أدب/عربي/أحياء
    مالقاش مقطع في `kemet_documents`، فالنموذج جاوب من دماغه بلا مصدر.)"""
    try:
        return tuple(sorted({row["subject_id"] for row in load_rows()}))
    except Exception:  # noqa: BLE001 — الفهرس مش موجود؟ نرجع للأساس
        return ("math",)


SEEDED_SUBJECTS = _all_subject_ids()


def document_rows(subject_ids: tuple[str, ...] = SEEDED_SUBJECTS) -> list[dict]:
    """مقاطع بحث من فهرس المنهج: مقطع لكل بنك، بمحتواه المتاح.

    **مهم:** ده مش نص الدرس — الفهرس اللي عندنا فيه اسم البنك وكلماته المفتاحية
    بس. المقاطع دي بتخلي الاسترجاع والاستشهاد يشتغلوا بمعرّفات المنهج الحقيقية،
    ولما نصوص الدروس توصل بتتحل محل الـbody.
    """
    wanted = set(subject_ids)
    rows: list[dict] = []
    for row in load_rows():
        if row["subject_id"] not in wanted:
            continue
        heading = f"{row['subject_name']} — {row['branch_name']} — {row['bank_name']}"
        body = " ".join([row["bank_name"], *row["keywords"]])
        rows.append({
            "doc_id": DOC_PREFIX + row["subject_id"],
            "page": 1,
            "heading": heading[:300],
            "body": body.strip()[:2000],
            "bank_key": row["bank_key"],
        })
    return rows


async def seed_documents(session, subject_ids: tuple[str, ...] = SEEDED_SUBJECTS) -> int:
    """تحميل مقاطع الفهرس في `kemet_documents` — بصمة تمنع أي كتابة متكررة.

    (١٦ ديسمبر ٢٠٢٦) قبل كده كل إقلاع كان بيمسح ويكتب من جديد، والقاعدة كانت
    بتكبر ~١٤٠٠ صف كل نشر. دلوقتي: نفس المحتوى = صفر كتابة.
    """
    import hashlib as _hashlib

    rows = document_rows(subject_ids)
    if not rows:
        return 0
    digest = _hashlib.sha256()
    for row in rows:
        digest.update(str(row["doc_id"]).encode("utf-8"))
        digest.update(str(row.get("heading") or "").encode("utf-8"))
        digest.update(str(row.get("body") or "").encode("utf-8"))
    version = digest.hexdigest()[:16]
    stored = await _stored_version(session, "curriculum_index")
    if stored and stored == version:
        logger.info("curriculum index up to date (%s) — skip", version)
        return 0
    await session.execute(text(
        "DELETE FROM public.kemet_documents "
        "WHERE doc_id LIKE 'curriculum:%' AND doc_id NOT LIKE 'curriculum-text:%'"))
    await session.commit()
    import asyncio as _asyncio

    for start in range(0, len(rows), 500):
        batch = rows[start:start + 500]
        await session.execute(
            text(
                "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
                "VALUES (:doc_id, :page, :heading, :body)"
            ),
            [{"doc_id": row["doc_id"], "page": row["page"],
              "heading": row["heading"], "body": row["body"]} for row in batch],
        )
        await session.commit()
        await _asyncio.sleep(0.1)
    await _save_version(session, version, "curriculum_index")
    logger.info("curriculum index seeded: %s rows (%s)", len(rows), version)
    return len(rows)

# ------------------------------------------------- نصوص بنوك الأسئلة (الدروس)

LESSON_GLOB = "data/curriculum-lesson-*.json"
LESSON_FILE = "data/curriculum-lesson-chunks.json"


def lesson_files(path: str | None = None) -> list:
    """ملفات المحتوى: ملف لكل مادة + الكتب + الـOCR.

    (١٦ ديسمبر ٢٠٢٦) الملف الواحد بقى ٣٤ ألف مقطع، وتحميله في الذاكرة مرة
    واحدة = مئات الميجا RAM. فالمحتوى بقى ملفات صغيرة، والتحميل بيمشي عليها
    واحدة واحدة.
    """
    from pathlib import Path as _Path

    if path:
        target = _Path(path)
        return [target] if target.exists() else []
    root = _Path(__file__).resolve().parents[2]
    files = sorted(root.glob(LESSON_GLOB))
    if files:
        return files
    legacy = root / LESSON_FILE
    return [legacy] if legacy.exists() else []


def _load_file(target) -> list[dict]:
    """صفوف ملف واحد. ملف خربان مايكسرش التشغيل."""
    import json as _json

    try:
        data = _json.loads(target.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        logger.warning("lesson file unreadable: %s", target)
        return []
    if not isinstance(data, list):
        return []
    return [row for row in data if row.get("doc_id") and row.get("body")]


def lesson_rows(path: str | None = None) -> list[dict]:
    """كل المقاطع اللي فيها نص فعلي، من كل الملفات."""
    rows: list[dict] = []
    for target in lesson_files(path):
        rows.extend(_load_file(target))
    return rows


def content_version_files(files) -> str:
    """بصمة المحتوى: اسم الملف + الـdoc_id + طول النص. نفس المحتوى = نفس البصمة."""
    import hashlib

    digest = hashlib.sha256()
    for target in files:
        digest.update(target.name.encode("utf-8"))
        for row in _load_file(target):
            digest.update(str(row.get("doc_id") or "").encode("utf-8"))
            digest.update(str(len(str(row.get("body") or ""))).encode("utf-8"))
    return digest.hexdigest()[:16]


async def content_version(rows: list[dict] | None = None) -> str:
    """بصمة المحتوى من الملفات (أو من صفوف جاهزة لو اتبعتت)."""
    import hashlib

    if rows is None:
        return content_version_files(lesson_files())
    digest = hashlib.sha256()
    for row in rows:
        digest.update(str(row.get("doc_id") or "").encode("utf-8"))
        digest.update(str(len(str(row.get("body") or ""))).encode("utf-8"))
    return digest.hexdigest()[:16]


async def _stored_version(session, name: str = "lesson_chunks") -> str:
    try:
        await session.execute(text(
            "CREATE TABLE IF NOT EXISTS public.kemet_content_version ("
            "name text PRIMARY KEY, version text NOT NULL, "
            "updated_at timestamptz NOT NULL DEFAULT now())"))
        await session.commit()
        row = await session.execute(text(
            "SELECT version FROM public.kemet_content_version WHERE name = :n"), {"n": name})
        return str(row.scalar() or "")
    except Exception as error:  # noqa: BLE001 — الفحص مايمنعش التحميل
        logger.warning("content version read failed: %s", error)
        return ""


async def _save_version(session, version: str, name: str = "lesson_chunks") -> None:
    try:
        await session.execute(text(
            "INSERT INTO public.kemet_content_version (name, version) "
            "VALUES (:n, :v) "
            "ON CONFLICT (name) DO UPDATE SET version = :v, updated_at = now()"),
            {"v": version, "n": name})
        await session.commit()
    except Exception as error:  # noqa: BLE001
        logger.warning("content version write failed: %s", error)


async def _existing_doc_hashes(session) -> dict[str, str]:
    """doc_id → بصمة النص الموجود في القاعدة.

    البصمة مش الـdoc_id: نفس السؤال ممكن يتحسّن شرحه، والـid مايتغيرش.
    """
    hashes: dict[str, str] = {}
    for prefix in ("curriculum-text:%", "book-text:%"):
        try:
            result = await session.execute(text(
                "SELECT doc_id, md5(body) FROM public.kemet_documents WHERE doc_id LIKE :p"),
                {"p": prefix})
            for row in result:
                hashes[str(row[0])] = str(row[1])
        except Exception as error:  # noqa: BLE001
            logger.warning("doc hash read failed (%s): %s", prefix, error)
    return hashes


async def seed_lesson_chunks(session, path: str | None = None) -> int:
    """تحميل نصوص الدروس في `kemet_documents` — بالفرق (delta) مش بالمسح.

    قواعد ثابتة (١٦ ديسمبر ٢٠٢٦ — وقّعنا الموقع مرتين بسبب التحميل):
    ١. نفس بصمة المحتوى = مفيش تحميل خالص (restart بيقلع فورًا).
    ٢. delta: بيدخل الناقص بس ويمسح اللي اتشال، فإضافة مادة مش بتعيد كتابة
       ٣٤ ألف صف.
    ٣. ملف واحد في الذاكرة في المرة، دُفعات ٢٠٠ صف + commit + نفس قصير،
       ودفعة تفشل تتسجل وتكمل.
    """
    files = lesson_files(path)
    if not files:
        return 0
    version = content_version_files(files)
    stored = await _stored_version(session)
    if stored and stored == version:
        logger.info("lesson chunks up to date (%s) — skip", version)
        return 0
    existing = await _existing_doc_hashes(session)
    logger.info("lesson delta start: %s files, %s rows in db, version %s",
                len(files), len(existing), version)
    seen: set[str] = set()
    inserted = 0
    import asyncio as _asyncio
    import hashlib as _hashlib

    for target in files:
        rows = _load_file(target)
        if not rows:
            continue
        seen.update(str(row["doc_id"]) for row in rows)
        missing = [
            row for row in rows
            if existing.get(str(row["doc_id"]))
            != _hashlib.md5(str(row.get("body") or "").encode("utf-8")).hexdigest()
        ]
        if not missing:
            continue
        for start in range(0, len(missing), 200):
            batch = missing[start:start + 200]
            params = [{"doc_id": row["doc_id"], "page": int(row.get("page") or 1),
                       "heading": str(row.get("heading") or "")[:300],
                       "body": str(row.get("body") or "")[:2400]} for row in batch]
            try:
                # الجدول مالوش قيد unique على doc_id، فالإدخال والتحديث منفصلين:
                # الناقص بيتضاف، والموجود اللي نصه اتغير بيتحدّث.
                fresh = [row for row in params if row["doc_id"] not in existing]
                changed = [row for row in params if row["doc_id"] in existing]
                if fresh:
                    await session.execute(
                        text(
                            "INSERT INTO public.kemet_documents (doc_id, page, heading, body) "
                            "VALUES (:doc_id, :page, :heading, :body)"
                        ),
                        fresh,
                    )
                if changed:
                    await session.execute(
                        text(
                            "UPDATE public.kemet_documents SET page = :page, "
                            "heading = :heading, body = :body WHERE doc_id = :doc_id"
                        ),
                        changed,
                    )
                await session.commit()
                inserted += len(batch)
            except Exception as error:  # noqa: BLE001 — التحميل مايوقفش الخدمة
                logger.exception("lesson batch failed (%s @%s): %s", target.name, start, error)
                try:
                    await session.rollback()
                except Exception:  # noqa: BLE001
                    pass
            await _asyncio.sleep(0.2)
    stale = sorted(set(existing) - seen)
    for start in range(0, len(stale), 500):
        batch = stale[start:start + 500]
        try:
            # صف واحد لكل أمر: مفيش تفكيك قوائم ولا array binding.
            await session.execute(
                text("DELETE FROM public.kemet_documents WHERE doc_id = :doc_id"),
                [{"doc_id": doc_id} for doc_id in batch])
            await session.commit()
        except Exception as error:  # noqa: BLE001
            logger.exception("lesson stale delete failed @%s: %s", start, error)
            try:
                await session.rollback()
            except Exception:  # noqa: BLE001
                pass
    if inserted or stale:
        await _save_version(session, version)
        logger.info("lesson delta done: +%s inserted, %s stale removed", inserted, len(stale))
    return inserted
