"""اكتشاف الخروج عن المنهج: مطابقة كلمات محلية قبل ما السؤال يروح للموديل.

المصدر الوحيد للحقيقة هو **بنك الأسئلة الموجود** (`app.banks`) — مفيش جدول
منهج مخترع من عندنا. كل باب في البنك بيبقى «فصل»، وكلمات أسئلته بتبقى مفاتيحه.

ثلاث نتايج بس: `inside` (داخل المنهج) · `outside` (خارجه) · `ambiguous` (غامض).
الغامض **مابيرفضش**: بيسأل سؤال توضيحي واحد، لأن الرفض الغلط بيمنع سؤال منهجي.

كل تصنيف بيتسجل في `kemet_curriculum_log` للتدقيق.
"""

from __future__ import annotations

import re

import os
from functools import lru_cache

from sqlalchemy import text

INSIDE = 0.45        # نسبة كلمات السؤال اللي لقيناها في باب واحد
OUTSIDE = 0.12       # أقل من كده = خارجه
MIN_MARGIN = 0.08    # لازم الباب الأقرب يبان عن اللي بعده


def enabled() -> bool:
    return os.environ.get("KEMET_CURRICULUM_GUARD", "").strip().lower() in ("1", "true", "yes")


def _tokens(value: str) -> list[str]:
    from app import banks

    return banks.tokens(value)


@lru_cache(maxsize=1)
def _chapters() -> dict[str, set[str]]:
    """{اسم الباب: كلمات مفاتيحه} من بنك الأسئلة."""
    from app import banks

    chapters: dict[str, set[str]] = {}
    try:
        index = banks.index()
    except Exception:  # noqa: BLE001 — بنك مش متاح؟ نروح لجدول المنهج
        index = None
    for passage in getattr(index, "passages", []) or []:
        leaf = str(passage.get("leaf") or "").strip()
        if not leaf:
            continue
        bucket = chapters.setdefault(leaf, set())
        for token in _tokens(str(passage.get("question") or "")):
            if len(token) > 2:
                bucket.add(token)
    if not chapters:
        # البنك مش محمّل على السيرفر (banks.index() فاضي) — جدول المنهج بديل
        # بنفس الشكل: كل بنك = فصل، وكلماته المفتاحية = مفاتيحه.
        chapters = _curriculum_chapters()
    return chapters


def _curriculum_chapters() -> dict[str, set[str]]:
    """فصول من جدول المنهج (١٦٩٧ بنك) لما بنك الأسئلة مايكونش موجود."""
    from app.brain import curriculum

    try:
        rows = curriculum.load_rows()
    except (OSError, ValueError):
        return {}
    chapters: dict[str, set[str]] = {}
    for row in rows:
        name = f"{row['subject_name']} — {row['bank_name']}"
        bucket = chapters.setdefault(name, set())
        bucket.update(token for token in row["keywords"] if len(token) > 2)
    return chapters


# كلام مش من المنهج خالص. غيابه معناه إننا مش عارفين، ومش عارفين مش نفس
# «ده مش في منهجك»: ١٤١٦ سؤال حقيقي من بنكه كان بيتقاله عليه ده (١٦ ديسمبر).
OFF_SYLLABUS = ("مطعم", "وصفة", "طبخ", "أطبخ", "اطبخ", "كورة", "مباراة", "ماتش", "تذكرة",
                "فيلم", "مسلسل", "حجز", "أحجز", "احجز", "طيران", "فندق",
                "لابتوب", "موبايل", "بلايستيشن", "نتفليكس")
# «شغل» و«وظيفة» اتشالوا: «الشغل المبذول» في الفيزيا و«الوظيفة الأولى للنظرية»
# في علم النفس كلمات منهج. قاعدة أوسع كانت هتغلط في ١٢٧ سؤال حقيقي.


def classify(question: str) -> dict:
    """يصنّف السؤال: داخل/خارج/غامض، مع الباب الأقرب ونسبة الثقة."""
    tokens = [t for t in _tokens(str(question or "")) if len(t) > 2]
    chapters = _chapters()
    if not tokens or not chapters:
        return {"verdict": "ambiguous", "chapter": "", "confidence": 0.0,
                "reason": "مفيش كلمات كافية أو بنك الأسئلة مش متاح"}
    scores = []
    for name, keys in chapters.items():
        hits = sum(1 for token in tokens if token in keys)
        scores.append((hits / len(tokens), name))
    scores.sort(reverse=True)
    best_score, best_name = scores[0]
    runner_up = scores[1][0] if len(scores) > 1 else 0.0
    if best_score < OUTSIDE:
        from app import word_match

        body = str(question or "")
        if any(word_match.word_in(word, body) for word in OFF_SYLLABUS):
            return {"verdict": "outside", "chapter": best_name,
                    "confidence": round(best_score, 3),
                    "reason": "السؤال عن حاجة بره الدراسة"}
        # مطابقة ضعيفة مش دليل على إنه بره المنهج: صياغة الكتاب مش زي كلمات
        # الباب. بنسكت بدل ما نقول للطالب إن سؤال من كتابه مش في منهجه.
        return {"verdict": "ambiguous", "chapter": best_name,
                "confidence": round(best_score, 3),
                "reason": "المطابقة ضعيفة — مش كفاية عشان نقول إنه بره المنهج"}
    if best_score >= INSIDE and (best_score - runner_up) >= MIN_MARGIN:
        return {"verdict": "inside", "chapter": best_name,
                "confidence": round(best_score, 3),
                "reason": "كلمات السؤال متجمّعة في باب واحد"}
    return {"verdict": "ambiguous", "chapter": best_name,
            "confidence": round(best_score, 3),
            "reason": "المطابقة ضعيفة أو موزّعة على أكتر من باب"}


# البوابة بتحكم على أسئلة كتبه بس. «عاصمة أستراليا» و«الرئيس الحالي لفرنسا»
# كانوا بياخدوا «ده مش في منهجك» — ١٠ من ٤٠ مهمة في القياس (١٧ ديسمبر ٢٠٢٦).
# سؤال عن الدنيا بره المنهج بياخد جواب عام عادي.
CURRICULUM_SHAPE = ("درس", "باب", "وحدة", "الوحدة", "الكتاب", "منهج", "امتحان",
                    "تمرين", "مسألة", "الفصل", "مراجعة", "سؤال الكتاب", "صفحة",
                    # كلامه هو، اللي بيقوله تسعة بالليل قبل الامتحان:
                    # «اللي أخدناه في الحصة» مفيهاش ولا كلمة من اللي فوق.
                    "الحصة", "حصة", "أخدناه", "اخدناه", "خدنا", "المستر", "مستر",
                    "الشيخ", "الواجب", "واجب", "الملزمة", "ملزمة", "المذكرة", "مذكرة",
                    # صيغ أسئلة الكتب نفسها: «ما إعراب…»، «اذكر أقسام…»، «علل:…»،
                    # «عرف المصطلح:…». من غيرها سؤال نحو أو توحيد بياخد جواب
                    # عام بدل ما الكتاب يجاوب (١٧ ديسمبر ٢٠٢٦).
                    # بالصيغة مش بالكلمة: «اذكر» و«أقسام» لوحدهم بيلطشوا
                    # «اذكر لي أفضل مطعم» و«إيه أقسام البرمجة» (١٧ ديسمبر ٢٠٢٦).
                    "إعراب", "اعراب", "عرف المصطلح", "اذكر أقسام",
                    "عرف المصطلحات", "ما إعراب", "المعلوم من الدين")


def is_curriculum_question(text: str | None) -> bool:
    """السؤال عن كتبه؟ (شكل منهجي، أو باب مطابق)"""
    from app import word_match

    # الشكل المنهجي هو الفاصل، مش تشابه الكلمات: «عاصمة أستراليا» بتشبه باب
    # جغرافيا وبرضه سؤال عن الدنيا. اللي بيقول «درس» أو «باب» أو «امتحان» هو
    # اللي بيسأل عن كتابه.
    body = str(text or "")
    # «علل» أمر مدرسي في أول السؤال («علل: البكرة الملساء…»)، ومش أي «علل»
    # في نص كلامه.
    if re.match(r"\s*(?:علل|وضح|فسر)\s*[:،]", body):
        return True
    return any(word_match.word_in(word, body) for word in CURRICULUM_SHAPE)


def reply_for(decision: dict, question: str | None = None) -> str:
    """السطر اللي بيتقال للطالب حسب التصنيف (فاضي = كمّل عادي)."""
    verdict = decision.get("verdict")
    chapter = decision.get("chapter") or ""
    if question is not None and verdict in ("outside", "ambiguous") \
            and not is_curriculum_question(question):
        return ""
    if verdict == "outside":
        tail = f" أقرب باب عندك هو «{chapter}» — تحب نراجعه؟" if chapter else ""
        return "ده مش في منهجك." + tail
    if verdict == "ambiguous":
        tail = f" تقصد باب «{chapter}»؟" if chapter else " تقصد أي باب بالتحديد؟"
        return "عايز أتأكد الأول:" + tail
    return ""


async def log(session, owner_id, question: str, decision: dict) -> None:
    try:
        await session.execute(
            text(
                "INSERT INTO public.kemet_curriculum_log "
                "(owner_id, question, verdict, chapter, confidence) "
                "VALUES (:owner, :q, :verdict, :chapter, :confidence)"
            ),
            {"owner": owner_id, "q": str(question)[:500],
             "verdict": str(decision.get("verdict") or ""),
             "chapter": str(decision.get("chapter") or ""),
             "confidence": float(decision.get("confidence") or 0)},
        )
        await session.commit()
    except Exception:  # noqa: BLE001 — السجل مش حرج
        await session.rollback()
