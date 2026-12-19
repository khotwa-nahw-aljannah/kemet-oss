"""تغطية المنهج: فقرات مصدرية بمعرفات ثابتة، زوايا الأسئلة، الفقرات اليتيمة،
الفروع المهجورة، العناوين بلا تدريب، تنوع الأدلة، التمثيل المتقاطع، الأسئلة بلا موضع،
تغطية الاستثناءات والرسوم والنصوص المحفوظة، اختلاف الطبعات، وسلامة صيغة النفي.

بنود دفعة ٩ (high): ١٠٥١–١٠٧١.
"""
from __future__ import annotations

import hashlib
import re

ANGLES = ("تعريف", "شرط", "استثناء", "تعليل", "نتيجة")

EVIDENCE_TYPES = ("آية", "حديث", "إجماع", "قياس", "تعليل منقول")

_ARABIC_DIACRITICS = re.compile(r"[\u0617-\u061a\u064b-\u0652\u0670]")


def normalize(text: str) -> str:
    """توحيد النص قبل البصمة: تشكيل وألف ممدودة وياء وتطويل."""
    out = _ARABIC_DIACRITICS.sub("", str(text or ""))
    out = out.replace("\u0640", "").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    out = out.replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", out).strip()


def paragraph_fingerprint(lesson_id: str, text: str) -> dict:
    """بصمة ثابتة للفقرة: نفس النص بيدّي نفس المعرف (البند ١٠٥١)."""
    body = normalize(text)
    if not body:
        return {"ok": False, "verdict": "فقرة فاضية — مفيش بصمة"}
    digest = hashlib.sha1(f"{lesson_id}:{body}".encode("utf-8")).hexdigest()[:12]
    return {"ok": True, "id": f"p-{digest}", "lesson_id": lesson_id, "chars": len(body),
            "verdict": f"الفقرة {digest} ب{len(body)} حرف"}


def split_paragraphs(lesson_id: str, text: str, min_chars: int = 40) -> dict:
    """تقسيم الدرس لفقرات صغيرة بمعرفات ثابتة (البند ١٠٥١)."""
    parts = [p.strip() for p in re.split(r"\n\s*\n|\r\n\s*\r\n", str(text or "")) if p.strip()]
    kept, dropped = [], 0
    for part in parts:
        fp = paragraph_fingerprint(lesson_id, part)
        if not fp["ok"] or fp["chars"] < int(min_chars):
            dropped += 1
            continue
        kept.append({"id": fp["id"], "lesson_id": lesson_id, "text": part, "chars": fp["chars"]})
    if not kept:
        return {"ok": False, "paragraphs": [], "dropped": dropped,
                "verdict": "مفيش فقرة كبيرة كفاية في الدرس ده"}
    return {"ok": True, "paragraphs": kept, "dropped": dropped,
            "verdict": f"{len(kept)} فقرة مصدرية، و{dropped} جزء قصير اتجاهل"}


def _links(question: dict) -> list:
    raw = question.get("source_ids") or question.get("paragraph_ids") or []
    return [raw] if isinstance(raw, str) else list(raw)


def question_angles(paragraphs, questions) -> dict:
    """كل فقرة وزواياها المعرفية، والزوايا اللي مفيش عليها سؤال (البند ١٠٥٢)."""
    per_paragraph = {p["id"]: set() for p in paragraphs or []}
    for question in questions or []:
        angle = question.get("angle")
        for pid in _links(question):
            if pid in per_paragraph and angle in ANGLES:
                per_paragraph[pid].add(angle)
    report = []
    for pid, covered in per_paragraph.items():
        missing = [a for a in ANGLES if a not in covered]
        report.append({"id": pid, "covered": sorted(covered), "missing": missing})
    total_missing = sum(len(r["missing"]) for r in report)
    return {"ok": True, "paragraphs": report, "missing": total_missing,
            "verdict": f"{len(report)} فقرة و{total_missing} زاوية من غير سؤال"}


def orphan_paragraphs(paragraphs, questions) -> dict:
    """الفقرات اللي مفيش سؤال منشور مرتبط بيها (البند ١٠٥٣)."""
    linked = set()
    for question in questions or []:
        if question.get("published", True):
            linked.update(_links(question))
    orphans = [{"id": p["id"], "lesson_id": p.get("lesson_id", ""),
                "excerpt": str(p.get("text", ""))[:60]}
               for p in paragraphs or [] if p["id"] not in linked]
    if orphans:
        return {"ok": False, "orphans": orphans,
                "verdict": f"{len(orphans)} فقرة من غير أي سؤال منشور — محتاجة ارتباط"}
    return {"ok": True, "orphans": [], "verdict": "كل فقرة ليها سؤال منشور"}


def _node_map(nodes) -> dict:
    return {n["id"]: n for n in nodes or []}


def _ancestors(node_id: str, nodes: dict) -> list:
    chain, seen = [], set()
    current = nodes.get(node_id, {}).get("parent")
    while current and current in nodes and current not in seen:
        seen.add(current)
        chain.append(current)
        current = nodes[current].get("parent")
    return chain


def branch_questions(nodes, questions) -> dict:
    """عدد الأسئلة لكل فرع مع إظهار الفروع الصفرية (البند ١٠٥٥)."""
    counts = {n["id"]: 0 for n in nodes or []}
    for question in questions or []:
        for node_id in _links(question) + [question.get("node_id")]:
            if node_id in counts:
                counts[node_id] += 1
                for parent in _ancestors(node_id, _node_map(nodes)):
                    counts[parent] += 1
    empty = [nid for nid, count in counts.items() if count == 0]
    return {"ok": not empty, "counts": counts, "empty": empty,
            "verdict": (f"{len(empty)} فرع من غير أي سؤال" if empty
                        else f"كل الفروع ({len(counts)}) فيها أسئلة")}


def headings_without_training(nodes, questions) -> dict:
    """عناوين مفيش تحتها سؤال مباشر ولا موروث (البند ١٠٥٧)."""
    index = _node_map(nodes)
    direct = {q.get("node_id") for q in questions or [] if q.get("node_id")}
    inherited = set()
    for node_id in direct:
        inherited.update(_ancestors(node_id, index))
    covered = direct | inherited
    bare = [{"id": n["id"], "title": n.get("title", "")}
            for n in nodes or [] if n["id"] not in covered]
    if bare:
        return {"ok": False, "bare": bare,
                "verdict": f"{len(bare)} عنوان من غير تدريب مباشر أو موروث"}
    return {"ok": True, "bare": [], "verdict": "كل عنوان تحته تدريب"}


def evidence_diversity(questions, source_types) -> dict:
    """أنواع الأدلة في الأسئلة مقابل اللي في المادة المصدرية (البند ١٠٥٨)."""
    used = {q.get("evidence") for q in questions or [] if q.get("evidence") in EVIDENCE_TYPES}
    available = {t for t in (source_types or []) if t in EVIDENCE_TYPES}
    missing = sorted(available - used)
    unknown = sorted({q.get("evidence") for q in questions or []
                      if q.get("evidence") and q.get("evidence") not in EVIDENCE_TYPES})
    if unknown:
        return {"ok": False, "unknown": unknown,
                "verdict": "أنواع دليل مش معروفة: " + "، ".join(unknown)}
    if missing:
        return {"ok": False, "used": sorted(used), "missing": missing,
                "verdict": "المادة فيها " + "، ".join(missing) + " ومفيش سؤال عليها"}
    return {"ok": True, "used": sorted(used), "missing": [],
            "verdict": f"الأسئلة بتغطي كل أنواع الدليل ({len(available)})"}


def concept_positions(concept: dict) -> dict:
    """المفهوم الواحد بعدة مواضع: بنحسب المواضع اللي ليها سؤال مستقل (البند ١٠٦٠)."""
    positions = list(concept.get("positions") or [])
    with_question = [p for p in positions if p.get("question_id")]
    if not positions:
        return {"ok": False, "verdict": "المفهوم من غير مواضع — مفيش قياس"}
    if len(with_question) < len(positions):
        return {"ok": False, "positions": len(positions), "covered": len(with_question),
                "verdict": f"{len(positions) - len(with_question)} موضع من غير سؤال مستقل"}
    return {"ok": True, "positions": len(positions), "covered": len(with_question),
            "verdict": f"كل المواضع ({len(positions)}) ليها أسئلة مستقلة"}


def questions_without_source(questions) -> dict:
    """سؤال بمعرف درس بس من غير فقرة أو صفحة محددة (البند ١٠٦٢)."""
    loose = [{"id": q.get("id"), "lesson_id": q.get("lesson_id", "")}
             for q in questions or []
             if not _links(q) and not q.get("page") and not q.get("source_node_id")]
    if loose:
        return {"ok": False, "loose": loose, "blocked": True,
                "verdict": f"{len(loose)} سؤال بلا موضع محدد — مش هيتنشر قبل ما يتحدد"}
    return {"ok": True, "loose": [], "verdict": "كل سؤال ليه موضع محدد"}


_EXCEPTION_MARKS = ("إلا", "الا", "غير", "عدا", "سوى", "بشرط", "ما لم")


def exception_coverage(paragraphs, questions) -> dict:
    """الاستثناءات المهمة في المحتوى لازم يكون عليها سؤال (البند ١٠٦٤)."""
    untested = []
    for paragraph in paragraphs or []:
        text = str(paragraph.get("text", ""))
        if not any(mark in text for mark in _EXCEPTION_MARKS):
            continue
        tested = any(paragraph["id"] in _links(q) and q.get("angle") in ("استثناء", "شرط")
                     for q in questions or [])
        if not tested:
            untested.append({"id": paragraph["id"], "excerpt": text[:60]})
    if untested:
        return {"ok": False, "untested": untested,
                "verdict": f"{len(untested)} استثناء/شرط من غير سؤال بيختبره"}
    return {"ok": True, "untested": [], "verdict": "كل استثناء مهم عليه سؤال"}


def chapter_boundary_conflict(chapters, questions) -> dict:
    """صفحة المصدر المحفوظة ضد حدود الباب (البند ١٠٦٦)."""
    index = {c["id"]: c for c in chapters or []}
    conflicts = []
    for question in questions or []:
        chapter = index.get(question.get("chapter_id"))
        page = question.get("page")
        if not chapter or page is None:
            continue
        if not (int(chapter.get("start", 0)) <= int(page) <= int(chapter.get("end", 0))):
            conflicts.append({"question": question.get("id"), "page": int(page),
                              "chapter": chapter["id"]})
    if conflicts:
        return {"ok": False, "conflicts": conflicts,
                "verdict": f"{len(conflicts)} سؤال صفحته برّه حدود بابه"}
    return {"ok": True, "conflicts": [], "verdict": "حدود الأبواب متوافقة مع الصفحات"}


def text_coverage(required_texts, questions) -> dict:
    """كل نص محفوظ مطلوب وليه سؤال من النوع المتاح (البند ١٠٦٧)."""
    by_text = {}
    for question in questions or []:
        if question.get("text_id"):
            by_text.setdefault(question["text_id"], set()).add(question.get("kind", ""))
    gaps = []
    for text in required_texts or []:
        kinds = by_text.get(text["id"], set())
        if not kinds:
            gaps.append({"id": text["id"], "missing": "مفيش أي سؤال"})
        elif text.get("allowed_kinds") and not (kinds & set(text["allowed_kinds"])):
            gaps.append({"id": text["id"],
                         "missing": "مفيش نوع مسموح: " + "، ".join(text["allowed_kinds"])})
    if gaps:
        return {"ok": False, "gaps": gaps,
                "verdict": f"{len(gaps)} نص محفوظ من غير سؤال مناسب"}
    return {"ok": True, "gaps": [], "verdict": "كل النصوص المحفوظة مغطاة"}


def figure_coverage(figures, questions) -> dict:
    """كل رسم/جدول أصلي مربوط بسؤال بيقرا بياناته (البند ١٠٦٩)."""
    linked = {q.get("figure_id") for q in questions or [] if q.get("figure_id")}
    bare = [{"id": f["id"], "page": f.get("page"), "kind": f.get("kind", "")}
            for f in figures or [] if f["id"] not in linked]
    if bare:
        return {"ok": False, "bare": bare,
                "verdict": f"{len(bare)} رسم/جدول من غير سؤال بيستخدمه"}
    return {"ok": True, "bare": [], "verdict": "كل الرسوم والجداول مربوطة بأسئلة"}


def edition_drift(questions, paragraphs, edition: str) -> dict:
    """أسئلة مربوطة بفقرات مش موجودة في الطبعة الجديدة (البند ١٠٧٠)."""
    present = {p["id"] for p in paragraphs or []}
    drift = [{"id": q.get("id"), "paragraph": pid}
             for q in questions or []
             for pid in _links(q)
             if q.get("edition", edition) == edition and pid not in present]
    if drift:
        return {"ok": False, "drift": drift, "edition": edition,
                "verdict": f"{len(drift)} سؤال مربوط بفقرة اتغيرت في الطبعة {edition}"}
    return {"ok": True, "drift": [], "edition": edition,
            "verdict": f"مفيش سؤال معلّق على فقرة قديمة في الطبعة {edition}"}


_NEGATION = re.compile(r"(?<![\u0621-\u064a])(لا|لم|لن|ليس|ليست|غير|عدا|سوى|إلا|الا|دون)(?![\u0621-\u064a])")


def negation_review(question: dict) -> dict:
    """نفي مركب أو أكتر من أداة استثناء محتاج مراجعة بشرية (البند ١٠٧١)."""
    fields = [str(question.get("stem", ""))] + [str(c) for c in question.get("choices") or []]
    hits = []
    for index, field in enumerate(fields):
        found = _NEGATION.findall(field)
        if found:
            hits.append({"field": "السؤال" if index == 0 else f"اختيار {index}",
                         "tools": found})
    total = sum(len(h["tools"]) for h in hits)
    if total >= 2 or any(len(h["tools"]) >= 2 for h in hits):
        return {"ok": False, "review": True, "hits": hits, "count": total,
                "verdict": f"نفي مركب ({total} أداة) — محتاج مراجعة بشرية"}
    if total == 1:
        return {"ok": True, "review": False, "hits": hits, "count": 1,
                "verdict": "نفي واحد بسيط — مقبول"}
    return {"ok": True, "review": False, "hits": [], "count": 0, "verdict": "مفيش نفي"}
