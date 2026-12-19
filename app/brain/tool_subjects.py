"""تصنيف تقريبي لأدوات `docs/TOOLS.csv` على مواد المنهج.

**تقريبي ومحتاج مراجعة بشرية.** التصنيف بكلمات مفتاحية بس. الأداة اللي مش
واضحة بتتحط «غير مصنّف» — مش تحت مادة بالغلط، لأن أداة في المادة الغلط أسوأ
من أداة غير مصنّفة.
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_CSV = ROOT / "docs" / "TOOLS.csv"
UNCLASSIFIED = "غير مصنّف"

# كلمات مفتاحية لكل مادة (id من فهرس المنهج). القايمة دي اجتهاد بشري مبدئي.
SUBJECT_HINTS: dict[str, list[str]] = {
    "bio": ["أحياء", "خلية", "وراثة", "dna", "تشريح", "نبات", "حيوان", "bio"],
    "chem": ["كيمياء", "تفاعل", "ذرة", "مركب", "chem", "عنصر", "محلول"],
    "phy": ["فيزياء", "قوة", "حركة", "كهرباء", "phys", "طاقة", "ضوء"],
    "math": ["رياضيات", "جبر", "هندسة", "تفاضل", "تكامل", "math", "معادلة"],
    "amath": ["رياضيات تطبيقية", "ميكانيكا", "استاتيكا", "ديناميكا", "applied"],
    "stat": ["إحصاء", "احصاء", "statistics", "احتمال", "متوسط"],
    "en": ["إنجليزي", "انجليزي", "english", "grammar", "vocab"],
    "enza": ["إنجليزي أزهر", "ازهر english"],
    "lang2": ["لغة أجنبية ثانية", "فرنساوي", "فرنسية", "french", "ألماني", "german"],
    "ar": ["عربي", "قواعد عربي"],
    "gen": ["عربي عام ٢٠٢٧", "بنوك ٢٠٢٧"],
    "isla": ["إسلامي", "اسلامي", "شرعي", "فتوى", "سيرة"],
    "islen": ["islamic"],
    "hadith": ["حديث", "إسناد", "اسناد", "hadith", "رواة"],
    "tafsir": ["تفسير", "آية", "اية", "قرآن", "قران"],
    "tawhid": ["توحيد", "عقيدة"],
    "fiqh": ["فقه", "صلاة", "زكاة", "صوم", "حج", "معاملات"],
    "nahw": ["نحو", "إعراب", "اعراب"],
    "sarf": ["صرف", "تصريف"],
    "balagha": ["بلاغة", "استعارة", "تشبيه"],
    "adab_nusus": ["أدب ونصوص", "نصوص"],
    "adab_mutalaa": ["مطالعة"],
    "insha": ["إنشاء", "انشاء", "تعبير"],
    "py": ["نمط امتحان الأزهر"],
    "tar": ["تاريخ", "حرب", "دولة"],
    "geog": ["جغرافيا", "مناخ", "خريطة", "سكان"],
    "psy": ["نفس", "psych", "اجتماع", "مجتمع", "سلوك"],
}


def _norm(value: str) -> str:
    from app.brain import repeat_detector

    return repeat_detector.normalise_arabic(str(value or ""))


def load_tools(path: Path | None = None) -> list[dict]:
    source = Path(path or TOOLS_CSV)
    if not source.exists():
        return []
    with source.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def subject_ids(path: Path | None = None) -> set[str]:
    from app.brain import curriculum

    try:
        return {row["subject_id"] for row in curriculum.load_rows(path)}
    except (OSError, ValueError):
        return set()


def classify_tool(tool: dict, known_subjects: set[str] | None = None) -> str:
    """مادة واحدة للأداة، أو «غير مصنّف». مفيش مادة مش موجودة في الفهرس."""
    known = subject_ids() if known_subjects is None else known_subjects
    body = _norm(" ".join(str(tool.get(key) or "") for key in
                          ("service", "action", "what", "scope")))
    if not body:
        return UNCLASSIFIED
    scores: list[tuple[int, str]] = []
    for subject_id, hints in SUBJECT_HINTS.items():
        if known and subject_id not in known:
            continue
        hits = sum(1 for hint in hints if _norm(hint) and _norm(hint) in body)
        if hits:
            scores.append((hits, subject_id))
    if not scores:
        return UNCLASSIFIED
    scores.sort(reverse=True)
    if len(scores) > 1 and scores[0][0] == scores[1][0]:
        return UNCLASSIFIED  # تعادل = مش واضح
    return scores[0][1]


def registry(path: Path | None = None) -> dict:
    """التصنيف كامل مع الأعداد — ده اللي بيطلع من الـAPI."""
    tools = load_tools(path)
    known = subject_ids()
    names = {}
    try:
        from app.brain import curriculum

        names = {row["subject_id"]: row["subject_name"] for row in curriculum.load_rows()}
    except (OSError, ValueError):
        names = {}
    buckets: dict[str, list[dict]] = {}
    for tool in tools:
        subject = classify_tool(tool, known)
        buckets.setdefault(subject, []).append({
            "n": tool.get("n") or "",
            "service": tool.get("service") or "",
            "action": tool.get("action") or "",
        })
    classified = sum(len(v) for k, v in buckets.items() if k != UNCLASSIFIED)
    return {
        "approximate": True,
        "note": "تصنيف تقريبي بكلمات مفتاحية — محتاج مراجعة بشرية.",
        "total": len(tools),
        "classified": classified,
        "unclassified": len(buckets.get(UNCLASSIFIED, [])),
        "subjects": [
            {"subject_id": key, "subject_name": names.get(key, key), "tools": len(value)}
            for key, value in sorted(buckets.items(), key=lambda item: -len(item[1]))
            if key != UNCLASSIFIED
        ],
        "unclassified_examples": [item["action"] for item in buckets.get(UNCLASSIFIED, [])[:5]],
    }
