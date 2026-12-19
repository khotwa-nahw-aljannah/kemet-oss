"""ذاكرة الكيانات والعلاقات: مين مين، وإيه اللي بينهم، وثقة كل مجال.

فوق طبقة الحقائق (`assistant_memory`): الحقيقة بتقول «بيحب الشاي»، والعلاقة
بتقول «محمد أخو صاحب الحساب» — ودي حاجة الموديل مايقدرش يستنتجها من الحقائق.
كل مجال (دراسة/صحة/فلوس/ناس) ليه رصيد ثقة من تأكيدات وتكذيبات صاحب الحساب.
"""

from __future__ import annotations

import hashlib
import re

DOMAINS = ("ناس", "دراسة", "صحة", "فلوس", "عام")
CONFIDENT = 0.75
MIDDLE = 0.5

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS public.kemet_user_entities (
        id bigserial PRIMARY KEY,
        user_id text NOT NULL,
        name text NOT NULL,
        entity_key text NOT NULL,
        kind text NOT NULL DEFAULT 'شخص',
        domain text NOT NULL DEFAULT 'عام',
        confidence double precision NOT NULL DEFAULT 0.8,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (user_id, entity_key)
    )""",
    """CREATE TABLE IF NOT EXISTS public.kemet_user_relations (
        id bigserial PRIMARY KEY,
        user_id text NOT NULL,
        subject_key text NOT NULL,
        relation text NOT NULL,
        object_key text NOT NULL,
        domain text NOT NULL DEFAULT 'عام',
        confidence double precision NOT NULL DEFAULT 0.8,
        confirmations integer NOT NULL DEFAULT 1,
        contradictions integer NOT NULL DEFAULT 0,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (user_id, subject_key, relation, object_key)
    )""",
    """CREATE TABLE IF NOT EXISTS public.kemet_domain_trust (
        user_id text NOT NULL,
        domain text NOT NULL,
        confirmations integer NOT NULL DEFAULT 0,
        contradictions integer NOT NULL DEFAULT 0,
        updated_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (user_id, domain)
    )""",
    """CREATE TABLE IF NOT EXISTS public.kemet_fact_entities (
        user_id text NOT NULL,
        fact_key text NOT NULL,
        entity_key text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (user_id, fact_key, entity_key)
    )""",
    "CREATE INDEX IF NOT EXISTS kemet_user_relations_user_idx "
    "ON public.kemet_user_relations (user_id, updated_at DESC)",
)


def entity_key(name: str) -> str:
    """مفتاح ثابت للاسم: تطبيع عربي + بصمة، عشان «محمد» و«محمّد» كيان واحد."""
    text = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", str(name or ""))
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ى", "ي").replace("ة", "ه")
    text = re.sub(r"[^\u0621-\u064A0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


# المجال بيتخمّن من كلمة العلاقة نفسها: «أخو» علاقة ناس مش «عام».
DOMAIN_HINTS = {
    "ناس": ("اخو", "اخت", "اب", "ام", "ابن", "ابنه", "بنت", "زوج", "زوجه", "صاحب",
            "صديق", "زميل", "جار", "خال", "عم", "خاله", "عمه", "جد", "جده"),
    "دراسة": ("يدرس", "بيدرس", "ماده", "منهج", "مدرسه", "ثانويه", "ازهري", "امتحان",
              "كتاب", "فقه", "نحو", "تفسير", "حديث"),
    "صحة": ("دكتور", "دوا", "مرض", "مستشفي", "علاج", "حساسيه", "سكر", "ضغط"),
    "فلوس": ("راتب", "مصروف", "فلوس", "حساب", "بنك", "قرض", "ميزانيه", "سعر"),
}


def _guess_domain(relation: str) -> str:
    text = _clean(relation).replace("أ", "ا").replace("إ", "ا").replace("ة", "ه")
    for domain, hints in DOMAIN_HINTS.items():
        if any(hint in text for hint in hints):
            return domain
    return "عام"


def _domain(domain: str) -> str:
    value = _clean(domain)
    return value if value in DOMAINS else "عام"


async def ensure_tables(session) -> None:
    from sqlalchemy import text

    for statement in SCHEMA:
        await session.execute(text(statement))
    await session.commit()


async def remember_entity(session, user_id: str, name: str, kind: str = "شخص",
                          domain: str = "عام", confidence: float = 0.8) -> dict:
    from sqlalchemy import text

    clean = _clean(name)
    if not clean:
        raise ValueError("مفيش اسم أحفظه")
    key = entity_key(clean)
    await session.execute(
        text("INSERT INTO public.kemet_user_entities "
             "(user_id, name, entity_key, kind, domain, confidence) "
             "VALUES (:user_id, :name, :key, :kind, :domain, :confidence) "
             "ON CONFLICT (user_id, entity_key) DO UPDATE "
             "SET name = EXCLUDED.name, kind = EXCLUDED.kind, domain = EXCLUDED.domain, "
             "    confidence = GREATEST(public.kemet_user_entities.confidence, "
             "                          EXCLUDED.confidence), updated_at = now()"),
        {"user_id": str(user_id), "name": clean, "key": key, "kind": _clean(kind) or "شخص",
         "domain": _domain(domain), "confidence": float(confidence)},
    )
    await session.commit()
    return {"name": clean, "key": key}


async def relate(session, user_id: str, subject: str, relation: str, obj: str,
                 domain: str = "", confidence: float = 0.8) -> dict:
    """علاقة بين كيانين. التكرار بيزوّد التأكيد مش بيكرّر الصف."""
    from sqlalchemy import text

    subject_clean, obj_clean, relation_clean = _clean(subject), _clean(obj), _clean(relation)
    if not (subject_clean and obj_clean and relation_clean):
        raise ValueError("العلاقة محتاجة طرفين ونوع")
    if not _clean(domain):
        domain = _guess_domain(relation_clean)
    await remember_entity(session, user_id, subject_clean, domain=domain)
    await remember_entity(session, user_id, obj_clean, domain=domain)
    subject_key, object_key = entity_key(subject_clean), entity_key(obj_clean)
    row = (await session.execute(
        text("INSERT INTO public.kemet_user_relations "
             "(user_id, subject_key, relation, object_key, domain, confidence) "
             "VALUES (:user_id, :subject, :relation, :object, :domain, :confidence) "
             "ON CONFLICT (user_id, subject_key, relation, object_key) DO UPDATE "
             "SET confirmations = public.kemet_user_relations.confirmations + 1, "
             "    confidence = LEAST(1.0, GREATEST(public.kemet_user_relations.confidence, "
             "                       EXCLUDED.confidence) + 0.05), updated_at = now() "
             "RETURNING confirmations, contradictions, confidence"),
        {"user_id": str(user_id), "subject": subject_key, "relation": relation_clean,
         "object": object_key, "domain": _domain(domain),
         "confidence": float(confidence)},
    )).fetchone()
    await session.commit()
    return {"subject": subject_clean, "relation": relation_clean, "object": obj_clean,
            "confirmations": int(row[0]), "contradictions": int(row[1]),
            "confidence": float(row[2])}


async def contradict(session, user_id: str, subject: str, relation: str, obj: str,
                     domain: str = "عام") -> int:
    """صاحب الحساب قال إن العلاقة دي غلط: الثقة تنزل، والصف مايتمسحش فورًا."""
    from sqlalchemy import text

    result = await session.execute(
        text("UPDATE public.kemet_user_relations "
             "SET contradictions = contradictions + 1, "
             "    confidence = GREATEST(0.0, confidence - 0.4), updated_at = now() "
             "WHERE user_id = :user_id AND subject_key = :subject "
             "  AND relation = :relation AND object_key = :object"),
        {"user_id": str(user_id), "subject": entity_key(subject),
         "relation": _clean(relation), "object": entity_key(obj)},
    )
    await session.commit()
    if int(result.rowcount or 0):
        await note_trust(session, user_id, domain, ok=False)
    return int(result.rowcount or 0)


async def note_trust(session, user_id: str, domain: str, *, ok: bool) -> dict:
    """تأكيد أو تكذيب بيرفع/ينزّل رصيد المجال."""
    from sqlalchemy import text

    column = "confirmations" if ok else "contradictions"
    await session.execute(
        text(f"INSERT INTO public.kemet_domain_trust (user_id, domain, {column}) "
             f"VALUES (:user_id, :domain, 1) "
             f"ON CONFLICT (user_id, domain) DO UPDATE "
             f"SET {column} = public.kemet_domain_trust.{column} + 1, updated_at = now()"),
        {"user_id": str(user_id), "domain": _domain(domain)},
    )
    await session.commit()
    return await trust(session, user_id, domain)


async def trust(session, user_id: str, domain: str) -> dict:
    """رصيد الثقة: تنعيم لابلاس — مجال جديد يبدأ ٥٠٪ مش صفر ومش مية."""
    from sqlalchemy import text

    row = (await session.execute(
        text("SELECT confirmations, contradictions FROM public.kemet_domain_trust "
             "WHERE user_id = :user_id AND domain = :domain"),
        {"user_id": str(user_id), "domain": _domain(domain)},
    )).fetchone()
    good, bad = (int(row[0]), int(row[1])) if row else (0, 0)
    score = (good + 1) / (good + bad + 2)
    level = "واثق" if score >= CONFIDENT else ("متوسط" if score >= MIDDLE else "ضعيف")
    return {"domain": _domain(domain), "score": round(score, 3), "level": level,
            "confirmations": good, "contradictions": bad}


async def relations(session, user_id: str, limit: int = 20) -> list[dict]:
    from sqlalchemy import text

    rows = (await session.execute(
        text("SELECT s.name, r.relation, o.name, r.domain, r.confidence, "
             "       r.confirmations, r.contradictions "
             "FROM public.kemet_user_relations r "
             "JOIN public.kemet_user_entities s "
             "  ON s.user_id = r.user_id AND s.entity_key = r.subject_key "
             "JOIN public.kemet_user_entities o "
             "  ON o.user_id = r.user_id AND o.entity_key = r.object_key "
             "WHERE r.user_id = :user_id "
             "ORDER BY r.confidence DESC, r.updated_at DESC LIMIT :limit"),
        {"user_id": str(user_id), "limit": int(limit)},
    )).fetchall()
    return [{"subject": row[0], "relation": row[1], "object": row[2], "domain": row[3],
             "confidence": float(row[4]), "confirmations": int(row[5]),
             "contradictions": int(row[6])} for row in rows]


async def forget_entity(session, user_id: str, name: str) -> int:
    """مسح كيان بيمسح علاقاته معاه — كيان معلّق في الفراغ أسوأ من مفيش كيان."""
    from sqlalchemy import text

    key = entity_key(name)
    removed = await session.execute(
        text("DELETE FROM public.kemet_user_relations "
             "WHERE user_id = :user_id AND (subject_key = :key OR object_key = :key)"),
        {"user_id": str(user_id), "key": key},
    )
    await session.execute(
        text("DELETE FROM public.kemet_user_entities "
             "WHERE user_id = :user_id AND entity_key = :key"),
        {"user_id": str(user_id), "key": key},
    )
    await session.commit()
    return int(removed.rowcount or 0)


def _overlap(text: str, query: str) -> int:
    words = {word for word in re.split(r"\s+", str(query or "")) if len(word) > 2}
    return sum(1 for word in words if word in str(text or ""))


async def known_entity_named(
    session, user_id: str, message: str, *, limit: int = 100
) -> str | None:
    """اسم شخص/كيان محفوظ عندنا وظهر في الرسالة، أو None.

    السؤال عن شخص معروف («محمد أخويا صح؟») مش فيه كلمة شخصية، فبوابة
    `prompt_budget.needs_personal_context` كانت بتفوتها والذاكرة والعلاقات
    ماكانتش بتوصل للموديل أصلاً — يعني الذاكرة موجودة ومش مستخدمة. اسم
    محفوظ في الرسالة دليل كافي، والفحص استعلام واحد على أسماء الشخص بس.
    """
    from sqlalchemy import text

    # اسم المعامل `message` مش `text`: `text` اسم دالة SQLAlchemy اللي
    # بتستخدم تحت، ولو المعامل اسمه `text` الـimport بيكتب فوقه وبنفلتر
    # على نص غلط (اتظبط مرة بعد ما الفحص رجّع None والصفوف موجودة).
    body = _clean(message)
    if len(body) < 3:
        return None
    rows = (await session.execute(
        text("SELECT name FROM public.kemet_user_entities "
             "WHERE user_id = :user_id ORDER BY updated_at DESC LIMIT :limit"),
        {"user_id": str(user_id), "limit": int(limit)},
    )).fetchall()
    for row in rows:
        name = _clean(row[0])
        if len(name) >= 3 and name in body:
            return name
    return None


async def context_block(session, user_id: str, query: str = "", limit: int = 6) -> str:
    """بلوك العلاقات اللي ليها علاقة بالرسالة، ومعاه رصيد ثقة كل مجال ظاهر."""
    try:
        rows = await relations(session, user_id, limit=50)
    except Exception:  # noqa: BLE001 — ذاكرة العلاقات الواقعة ماتكسرش الرد
        return ""
    if not rows:
        return ""
    # العلاقة اللي نزلت تحت النص مش هنبني عليها كلام — بنسيبها تتصحح الأول.
    rows = [row for row in rows if row["confidence"] >= MIDDLE]
    if not rows:
        return ""
    ranked = sorted(
        rows,
        key=lambda row: (_overlap(f"{row['subject']} {row['object']}", query),
                         row["confidence"]),
        reverse=True)[:limit]
    lines = ["علاقات معروفة عندك (من كلام صاحب الحساب):"]
    for row in ranked:
        lines.append(f"- {row['subject']} ← {row['relation']} ← {row['object']} "
                     f"({row['domain']} · ثقة {row['confidence']:.2f})")
    # حقائق الكيان اللي السؤال عنه: أقرب كيان للرسالة بس، عشان البلوك مايتخنش.
    top_entity = ranked[0]["subject"] if ranked else ""
    if top_entity and _overlap(top_entity, query):
        entity_facts = await facts_about(session, user_id, top_entity, limit=3)
        if entity_facts:
            lines.append(f"حقائق عن {top_entity}:")
            lines += [f"- {fact}" for fact in entity_facts]
    domains = sorted({row["domain"] for row in ranked})
    for domain in domains:
        balance = await trust(session, user_id, domain)
        lines.append(f"رصيد الثقة في «{domain}»: {balance['level']} "
                     f"({balance['score']:.2f}) — استخدمه في تقدير كلامك.")
    return "\n".join(lines)


async def link_fact(session, user_id: str, fact_key: str, fact_text: str) -> int:
    """بيربط حقيقة بالكيانات اللي اسمها ظاهر فيها."""
    from sqlalchemy import text

    if not (fact_key and _clean(fact_text)):
        return 0
    names = (await session.execute(
        text("SELECT entity_key, name FROM public.kemet_user_entities "
             "WHERE user_id = :user_id"),
        {"user_id": str(user_id)},
    )).fetchall()
    linked = 0
    for key, name in names:
        if not name or name not in str(fact_text):
            continue
        result = await session.execute(
            text("INSERT INTO public.kemet_fact_entities (user_id, fact_key, entity_key) "
                 "VALUES (:user_id, :fact, :entity) ON CONFLICT DO NOTHING"),
            {"user_id": str(user_id), "fact": str(fact_key), "entity": key},
        )
        linked += int(result.rowcount or 0)
    await session.commit()
    return linked


async def facts_about(session, user_id: str, name: str, limit: int = 5) -> list[str]:
    """حقائق الكيان ده بس."""
    from sqlalchemy import text

    rows = (await session.execute(
        text("SELECT f.fact FROM public.kemet_fact_entities fe "
             "JOIN public.kemet_user_facts f "
             "  ON f.user_id = fe.user_id AND f.fact_key = fe.fact_key "
             "WHERE fe.user_id = :user_id AND fe.entity_key = :entity "
             "ORDER BY f.updated_at DESC LIMIT :limit"),
        {"user_id": str(user_id), "entity": entity_key(name), "limit": int(limit)},
    )).fetchall()
    return [row[0] for row in rows]
