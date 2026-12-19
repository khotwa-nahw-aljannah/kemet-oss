"""فهرس الكتب بميتاداتا كاملة (كتاب · صف · وحدة · صفحة) من اللي عندنا فعلًا.

المصدران اللي في المستودع:
1. `data/curriculum-index.json` — ٢٧ مادة ← ٨٥ فرع ← ١٦٩٧ موضوع (بنك)، وأسماء
   البنوك فيها مدى الصفحات («ص٧–٩»)، فالفروع = الوحدات والبنوك = موضوعات، وكل
   بنك معاه كلماته المفتاحية من نفس الملف.
2. `data/fiqh-internal-chunks.json` — ٢٩٨ مقطع من كتاب الفقه، كل مقطع فيه رقم
   صفحة، والكتاب معروف من اسم الملف اللي اتاخد منه.

اللي مش موجود بيتقال ناقص — مفيش تخمين. وإشارة الموضوع بتطلع بس لما موضوع
واحد يتفوّق بوضوح، وإلا بنقول «مفيش موضوع واحد واضح» ونسيب أقرب مواد.
"""
from __future__ import annotations

import json
import pathlib
import re

DEFAULT_CURRICULUM = pathlib.Path("data/curriculum-index.json")
DEFAULT_CHUNKS = pathlib.Path("data/fiqh-internal-chunks.json")

# ميتاداتا الكتب اللي عندنا — مستخرجة من اسم الملف المصدر نفسه.
BOOKS = {
    "fiqh:internal": {"book": "كتاب المرشد — فقه شافعي",
                      "grade": "الثاني الثانوي الأزهري", "subject": "الفقه"},
}

ARABIC = re.compile(r"[\u0621-\u064A]")
RAW_NAME = re.compile(r"^[\w.\- ]+$")
RAW_PREFIX = re.compile(r"^[A-Za-z_][\w.\-]*\s*\((.+)\)\s*$")
# الصفحات بتتكتب بصيغتين في الملف: «ص٧–٩» عربي و«(pp.4-13)» إنجليزي.
PAGES = re.compile(r"ص\s*([٠-٩\d]+)\s*(?:[–-]\s*([٠-٩\d]+))?")
PAGES_EN = re.compile(r"\bpp?\.\s*(\d+)\s*(?:[-–]\s*(\d+))?", re.IGNORECASE)
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
TASHKEEL = re.compile(r"[\u064B-\u0652\u0670\u0640]")

STOPWORDS = {"على", "عن", "في", "من", "إيه", "ايه", "هو", "هي", "ما", "ماذا",
             "لماذا", "إزاي", "ازاي", "يعني", "إمتى", "امتى", "ولا", "أو", "او",
             "التي", "الذي", "هذا", "هذه", "ذلك", "كل", "بعض", "غير", "حتى",
             "عند", "لكن", "كما", "بين", "جملة", "قول", "معنى",
             "the", "and", "for", "with", "that", "this", "which", "are", "was",
             "has", "been", "will", "not"}

# المادة اللي في التقييم واللي في الفهرس بيتسموا بأشكال مختلفة — التوحيد هنا.
FAMILY = {"اسلام": "اسلامي", "اسلامي": "اسلامي", "عربي": "عربي", "رياضيات": "رياضيات",
          "احياء": "احياء", "كيمياء": "كيمياء", "فيزياء": "فيزياء", "فقه": "فقه",
          "تفسير": "تفسير", "نحو": "نحو", "صرف": "صرف", "بلاغ": "بلاغ", "تاريخ": "تاريخ",
          "جغراف": "جغراف", "انجليز": "انجليز", "english": "انجليز", "توحيد": "توحيد",
          "حديث": "حديث", "ادب": "ادب", "نصوص": "ادب", "مطالع": "ادب",
          "نفس": "علم النفس", "اجتماع": "علم النفس"}

# العتبة اللي اتقاست: الكلمة موجودة في ≤٢٠ موضوع = محددة كفاية.
SPECIFIC_DF = 20
# أقل درجة نقبلها: كلمة واحدة محددة (df≤١٠) = ٢، أو كلمتين متوسطين = ٢.
MIN_SCORE = 2.0

_CACHE: dict[tuple, dict] = {}


def normalise(text: str) -> str:
    """توحيد عربي: تشكيل وتطويل · أإآ→ا · ة→ه · ى→ي · ؤ→و · ئ→ي."""
    body = TASHKEEL.sub("", str(text or ""))
    for old, new in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي"),
                     ("ؤ", "و"), ("ئ", "ي")):
        body = body.replace(old, new)
    return body.lower()


def words_of(text: str) -> list[str]:
    """كلمات السؤال بعد التوحيد، من غير كلمات الوقف."""
    return [word for word in re.findall(r"[\w\u0621-\u064A]{3,}", normalise(text))
            if word not in STOPWORDS]


def family(name: str) -> str:
    """عيلة المادة («رياضيات بحتة» و«رياضيات» عيلة واحدة)."""
    body = normalise(name)
    for key, value in FAMILY.items():
        if key in body:
            return value
    return body


def _pages(name: str) -> tuple[int | None, int | None]:
    text = str(name or "")
    match = PAGES.search(text)
    if match:
        start = int(match.group(1).translate(DIGITS))
        end = int(match.group(2).translate(DIGITS)) if match.group(2) else start
        return start, end
    match = PAGES_EN.search(text)
    if match:
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else start
        return start, end
    return None, None


LATIN_WORDS = re.compile(r"[A-Za-z]{3,}")
RAW_ID = re.compile(r"[a-z]{2,}_[a-z0-9]{2,}")


def _readable(name: str) -> bool:
    """اسم الموضوع مقروء؟ عربي، أو إنجليزي بكلمتين على الأقل.

    «1-1 Correlation: basics and Pearson» مقروء · «azy_chem_12 — azy_chem_12-…psv» لأ.
    """
    text = str(name or "")
    if ARABIC.search(text):
        return True
    # معرّف خام زي azy_chem_12 مش اسم بيتقرأ، حتى لو فيه كلمات لاتينية.
    if RAW_ID.search(text):
        return False
    return len(LATIN_WORDS.findall(text)) >= 2


def _clean_name(name: str) -> str:
    """اسم بنك لسه معرّفه الخام قدامه: «azy_bio63 (بنك الكتاب)» ← «بنك الكتاب»."""
    match = RAW_PREFIX.match(str(name or "").strip())
    return match.group(1).strip() if match else str(name or "").strip()


def _topic_doc(topic: dict) -> set:
    return set(words_of(f"{topic['unit']} {topic['topic']} {' '.join(topic['keywords'])}"))


def load(curriculum_path=DEFAULT_CURRICULUM, chunks_path=DEFAULT_CHUNKS) -> dict:
    """فهرس من الملفين: فروع المواد + موضوعاتها + مقاطع الكتب (متخزّن، مرة واحدة)."""
    key = (str(curriculum_path), str(chunks_path))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    index = {"branches": {}, "branch_by_id": {}, "books": dict(BOOKS), "subjects": {},
             "topics": [], "df": {}}
    curriculum_file = pathlib.Path(curriculum_path)
    if curriculum_file.exists():
        data = json.loads(curriculum_file.read_text(encoding="utf-8"))
        for subject in data.get("subjects") or []:
            name = str(subject.get("name") or "")
            index["subjects"][str(subject.get("id") or "")] = name
            for branch in subject.get("branches") or []:
                banks = branch.get("banks") or []
                bank_pages = [_pages(bank.get("name")) for bank in banks]
                pages = [page for pair in bank_pages for page in pair if page]
                unit = str(branch.get("name") or "")
                declared = sum(1 for bank in banks
                               if "لا صفحة" in str(bank.get("name") or ""))
                # معرّف الفرع مش فريد لوحده (azh مكرر ١٣ مرة) — المفتاح لازم
                # يشيل المادة معاه، وإلا فروع بتتداس بصمت.
                branch_key = f"{subject.get('id') or ''}:{branch.get('id') or unit}"
                index["branches"][branch_key] = {
                    "book": name,
                    "unit": unit,
                    "page": min(pages) if pages else None,
                    "page_end": max(pages) if pages else None,
                    "banks": len(banks),
                    "subject_id": str(subject.get("id") or ""),
                    # ليه مفيش صفحة: البنوك نفسها بتقول «لا صفحة كتاب»؟ ولا إحنا
                    # اللي مش عارفين؟ الفرق مهم عشان مانقولش «مش موجود» على حاجة موجودة.
                    "no_page_reason": ("" if pages else
                                       ("declared" if declared == len(banks) and banks
                                        else "unknown")),
                }
                if str(branch.get("id") or "") and branch_key == f"{subject.get('id') or ''}:{branch.get('id')}":
                    index["branch_by_id"].setdefault(str(branch.get("id")), []).append(branch_key)
                for bank in banks:
                    start, end = _pages(bank.get("name"))
                    topic_name = _clean_name(bank.get("name"))
                    index["topics"].append({
                        "book": name,
                        "unit": unit,
                        "topic": topic_name,
                        "page": start,
                        "page_end": end,
                        "keywords": [str(item) for item in (bank.get("keywords") or [])],
                        "questions": int(bank.get("questions") or 0),
                        "bank_id": str(bank.get("id") or bank.get("bank") or ""),
                        # اسم لسه معرّفه الخام مش بيقول للطالب حاجة.
                        "usable": _readable(topic_name),
                        "no_page_reason": ("" if start else
                                           ("declared" if "لا صفحة" in str(bank.get("name") or "")
                                            else "unknown")),
                    })
    chunks_file = pathlib.Path(chunks_path)
    if chunks_file.exists():
        chunks = json.loads(chunks_file.read_text(encoding="utf-8"))
        for chunk in chunks if isinstance(chunks, list) else []:
            doc_id = str(chunk.get("doc_id") or "")
            if not doc_id:
                continue
            meta = index["books"].setdefault(doc_id, {"book": doc_id, "grade": "",
                                                      "subject": "", "pages": []})
            meta.setdefault("pages", [])
            page = chunk.get("page")
            if page and page not in meta["pages"]:
                meta["pages"].append(page)
    for meta in index["books"].values():
        pages = sorted(meta.get("pages") or [])
        meta["page"] = pages[0] if pages else None
        meta["page_end"] = pages[-1] if pages else None
        meta["chunks"] = len(pages)
    # تكرار الكلمة عبر الموضوعات: بيحدد إذا كانت الكلمة محددة ولا عامة.
    df: dict[str, int] = {}
    for topic in index["topics"]:
        topic["_doc"] = _topic_doc(topic)
        for word in topic["_doc"]:
            df[word] = df.get(word, 0) + 1
    index["df"] = df
    _CACHE[key] = index
    return index


def find(index: dict, query: str, limit: int = 3) -> list[dict]:
    """الموضوع اللي السؤال بيشاور عليه — بشرط إنه يتفوّق بوضوح.

    بترجّع [] لما مفيش موضوع واحد واضح، وده مقصود: إشارة غلط أسوأ من مفيش.
    """
    words = words_of(query)
    if not words:
        return []
    df = index.get("df") or {}
    scored = []
    for topic in index.get("topics") or []:
        if not topic.get("usable", True):
            continue
        doc = topic.get("_doc") or _topic_doc(topic)
        specific = [word for word in words if word in doc and df.get(word, 0) <= SPECIFIC_DF]
        if not specific:
            continue
        score = sum(2.0 if df.get(word, 0) <= SPECIFIC_DF // 2 else 1.0 for word in specific)
        # كلمة واحدة متوسطة الخصوصية مش دليل كفاية — عايزين ≥٢ درجة.
        if score < MIN_SCORE:
            continue
        scored.append((score, {**topic, "matched": specific[:2]}))
    if not scored:
        return []
    scored.sort(key=lambda pair: -pair[0])
    # التعادل مش خطأ: بنعرض الاتنين بدل ما نخمّن واحد منهم.
    return [{**topic, "score": round(score, 2)} for score, topic in scored[:limit]]


def candidates(index: dict, query: str, limit: int = 2) -> list[str]:
    """مواد قريبة من كلام السؤال لما مفيش موضوع واحد واضح — قايمة مش حكم."""
    words = words_of(query)
    if not words:
        return []
    df = index.get("df") or {}
    per: dict[str, float] = {}
    for topic in index.get("topics") or []:
        if not topic.get("usable", True):
            continue
        doc = topic.get("_doc") or _topic_doc(topic)
        hits = [word for word in words if word in doc and df.get(word, 0) <= SPECIFIC_DF]
        if not hits:
            continue
        name = family(topic["book"])
        per[name] = per.get(name, 0.0) + sum(
            2.0 if df.get(word, 0) <= SPECIFIC_DF // 2 else 1.0 for word in hits)
    ranked = sorted(per.items(), key=lambda pair: -pair[1])
    return [name for name, _score in ranked[:limit]]


def _topic_place(topic: dict) -> str:
    """«الموضوع» — الوحدة، الكتاب (صX–Y) — والصفحة بتتقال ناقصة لو مش عندنا."""
    where = f"«{topic['topic']}» — {topic['unit']}، {topic['book']}"
    if topic.get("page"):
        pages = f"ص{topic['page']}"
        if topic.get("page_end") and topic["page_end"] != topic["page"]:
            pages += f"–{topic['page_end']}"
        return f"{where} ({pages})"
    return f"{where} (من غير رقم صفحة في اللي عندنا)"


def pointer_line(index: dict, query: str) -> str:
    """إشارة صريحة للموضوع — وبتقول صريح إنها مش مصدر للجملة.

    طبقتين: موضوع واحد واضح (موضوع · وحدة · كتاب · صفحة)، أو لما مفيش موضوع
    واحد، أقرب مواد بس — ومفيش تخمين في الحالتين.
    """
    best = find(index, query, limit=2)
    if best:
        top_score = best[0]["score"]
        tied = [topic for topic in best if topic["score"] >= top_score * 0.99]
        where = " أو ".join(_topic_place(topic) for topic in tied[:2])
        words = best[0].get("matched") or []
        tail = f" · طابقت كلمة «{'» و«'.join(words)}»" if words else ""
        return (f"أقرب موضوع في المنهج: {where}{tail} — دي إشارة للمراجعة، "
                "مش مصدر للجملة.")
    near = candidates(index, query, limit=2)
    if near:
        return ("مفيش موضوع واحد واضح في المنهج بيطابق السؤال — أقرب مواد: "
                + " · ".join(near) + " — دي إشارة للمراجعة، مش مصدر للجملة.")
    return ""


def enrich(hit: dict, index: dict | None = None) -> dict:
    """صف سجل من نتيجة استرجاع، مكمّل من الفهرس — والناقص بيفضل ناقص."""
    hit = hit or {}
    index = index if index is not None else load()
    doc_id = str(hit.get("doc_id") or "")
    entry = {"book": "", "grade": "", "unit": "", "page": hit.get("page")}
    meta = index["books"].get(doc_id)
    if meta:
        entry["book"] = meta.get("book") or ""
        entry["grade"] = meta.get("grade") or ""
        entry["unit"] = str(hit.get("heading") or "")
    else:
        subject = index["subjects"].get(doc_id.replace("curriculum:", ""), "")
        bare = str(hit.get("branch_id") or "")
        keys = index.get("branch_by_id", {}).get(bare) or []
        chosen = ""
        for key in keys:
            if subject and index["branches"].get(key, {}).get("book") == subject:
                chosen = key
                break
        if not chosen and keys:
            chosen = keys[0]
        branch = index["branches"].get(chosen or bare)
        if branch:
            entry["book"] = subject or branch["book"]
            entry["unit"] = branch["unit"]
            entry["page"] = entry["page"] or branch["page"]
        else:
            entry["book"] = str(hit.get("subject_name") or hit.get("source_name") or subject or "")
            entry["unit"] = str(hit.get("heading") or "")
    entry["missing"] = [name for name, value in (("الكتاب", entry["book"]),
                                                 ("الصف", entry["grade"]),
                                                 ("الوحدة", entry["unit"]),
                                                 ("الصفحة", entry["page"]))
                        if not value]
    return entry
