"""المصادر الشرعية والتحقق: شروط المسألة وحالاتها، الدليل المقرر ووجه الدلالة،
تقسيم الصفات والأحكام العقلية، عناصر التفسير المقررة، الحكم من واقعة معاصرة،
وتفريق الأحكام التكليفية.

قاعدة أساسية في الملف ده: مفيش اختراع مصدر. لو الدليل أو العنصر مش موجود في
البنك المخزن، البند بيرجع blocked وبيقول السبب.

بنود دفعة ٩ (high): ٩٥٥–٩٦٣.
"""
from __future__ import annotations

import re

HUKM_TERMS = {
    "فرض": {"definition": "ما طلبه الشارع طلبًا جازمًا بدليل قاطع، ويثاب فاعله ويعاقب تاركه",
            "talab": "جازم", "daleel": "قاطع", "iqab": True, "thawab": True},
    "واجب": {"definition": "ما طلبه الشارع طلبًا جازمًا بدليل ظني، ويثاب فاعله ويعاقب تاركه",
             "talab": "جازم", "daleel": "ظني", "iqab": True, "thawab": True},
    "ندب": {"definition": "ما طلبه الشارع طلبًا غير جازم، ويثاب فاعله ولا يعاقب تاركه",
            "talab": "غير جازم", "daleel": "ظني", "iqab": False, "thawab": True},
    "كراهة": {"definition": "ما نهى الشارع عنه نهيًا غير جازم، ويثاب تاركه ولا يعاقب فاعله",
              "talab": "غير جازم", "daleel": "ظني", "iqab": False, "thawab": False},
    "إباحة": {"definition": "ما خُيّر فيه بين الفعل والترك بلا ثواب ولا عقاب",
              "talab": "لا طلب", "daleel": "", "iqab": False, "thawab": False},
}

AQEEDAH_DIVISIONS = {
    "نفسية": ["الحياة", "العلم", "الإرادة", "القدرة", "السمع", "البصر", "الكلام"],
    "سلبية": ["القدم", "البقاء", "مخالفة الحوادث", "القيام بالنفس", "الوحدانية"],
    "معاني": ["صفات المعاني السبع المذكورة في النفسية"],
    "معنوية": ["كونه حيًّا", "عالمًا", "مريدًا", "قادرًا", "سميعًا", "بصيرًا", "متكلمًا"],
}

AQEEDAH_RULINGS = {
    "واجب": "ما لا يتصور في العقل عدمه، كوجود الله ووحدانيته",
    "جائز": "ما يصح وجوده وعدمه عقلاً، كإرسال الرسل وإحياء الموتى",
    "مستحيل": "ما لا يتصور في العقل وجوده، كالعدم والشريك",
}

BRANCH_MARKERS = {
    "العبادات": ("وضوء", "صلاة", "زكاة", "صوم", "حج", "طهارة", "غسل", "تيمم"),
    "المعاملات": ("بيع", "إجارة", "ربا", "شركة", "رهن", "وكالة", "سلم", "تقسيط"),
    "الأسرة": ("نكاح", "طلاق", "عدة", "نفقة", "خلع", "ميراث", "رضاع"),
    "الجنائز": ("جنازة", "دفن", "تكفين", "صلاة الجنازة"),
}


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def case_conditions(case: dict) -> dict:
    """شروط المسألة وموانعها وحالاتها كقائمة تحقق (البند ٩٥٥)."""
    if not case:
        return {"ok": False, "verdict": "مفيش مسألة في البنك"}
    conditions = [str(c) for c in (case.get("conditions") or []) if str(c).strip()]
    blockers = [str(b) for b in (case.get("blockers") or []) if str(b).strip()]
    states = [str(s) for s in (case.get("states") or []) if str(s).strip()]
    if not (conditions or blockers or states):
        return {"ok": False, "verdict": "المسألة مش مفككة لشروط وموانع وحالات في البنك"}
    checklist = [{"kind": "شرط", "text": c} for c in conditions] + \
                [{"kind": "مانع", "text": b} for b in blockers] + \
                [{"kind": "حالة", "text": s} for s in states]
    return {"ok": True, "checklist": checklist, "case": case.get("title", ""),
            "rule": "الحكم بغير شرطه أو مع وجود مانعه = إجابة ناقصة",
            "verdict": f"{len(conditions)} شرط و{len(blockers)} مانع و{len(states)} حالة"}


def apply_variants(case: dict, variants) -> dict:
    """حالات تطبيقية بتتغير نتيجتها بتغير الشرط أو الحالة (البند ٩٥٥)."""
    conditions = [str(c) for c in (case.get("conditions") or [])]
    rows = []
    for v in variants or []:
        missing = [c for c in conditions if c in (v.get("missing") or [])]
        hukm = v.get("hukm_when_broken") if missing else v.get("hukm", case.get("hukm", ""))
        rows.append({"scenario": v.get("scenario", ""), "broken": missing, "hukm": hukm})
    changed = [r for r in rows if r["broken"]]
    if not rows:
        return {"ok": False, "verdict": "مفيش حالات تطبيقية"}
    return {"ok": True, "rows": rows, "changed": len(changed),
            "verdict": (f"{len(changed)} حالة من {len(rows)} بيتغير فيها الحكم باختلاف الشرط"
                        if changed else "الحكم ثابت في كل الحالات — راجع صياغة الحالات")}


def daleel_for(issue: str, bank) -> dict:
    """الدليل المقرر للمسألة من خريطة الأدلة المخزنة، ووجه الدلالة (البند ٩٥٦)."""
    if not bank:
        return {"ok": False, "blocked": True, "state": "blocked",
                "reason": "مفيش بنك أدلة مخزون — مش هخترع دليلًا",
                "verdict": "blocked: مفيش بنك أدلة"}
    key = _norm(issue)
    for row in bank:
        if _norm(row.get("issue", "")) == key:
            if not str(row.get("text") or "").strip():
                return {"ok": False, "blocked": True, "state": "blocked",
                        "reason": "المسألة موجودة بس نص الدليل مش مخزون",
                        "verdict": "blocked: الدليل ناقص في البنك"}
            return {"ok": True, "issue": row.get("issue"), "kind": row.get("kind", ""),
                    "text": row["text"], "wajh": row.get("wajh", ""),
                    "rule": "الدليل لوحده مش كفاية — لازم وجه الدلالة منه على الحكم",
                    "verdict": f"الدليل المقرر ({row.get('kind', 'دليل')}) موجود"}
    return {"ok": False, "blocked": True, "state": "blocked",
            "reason": f"مفيش دليل مخزون لمسألة: {issue}",
            "verdict": "blocked: المسألة مش في خريطة الأدلة — مفيش اختراع"}


def answer_has_daleel(answer: str, issue: str, bank) -> dict:
    """هل الإجابة فيها دليل ووجه دلالة، ولا حكم وتعليل بس (البند ٩٥٦)."""
    found = daleel_for(issue, bank)
    text = _norm(answer)
    if not found.get("ok"):
        return {"ok": False, "blocked": found.get("blocked", False), "reason": found["reason"],
                "verdict": found["verdict"]}
    has_text = _norm(found["text"]) in text or any(
        w in text for w in _norm(found["text"]).split() if len(w) > 3)
    has_wajh = bool(found.get("wajh")) and any(
        w in text for w in _norm(found["wajh"]).split() if len(w) > 3)
    missing = [n for n, ok in (("نص الدليل", has_text), ("وجه الدلالة", has_wajh)) if not ok]
    return {"ok": not missing, "missing": missing,
            "verdict": ("الإجابة فيها الدليل ووجه الدلالة" if not missing
                        else "ناقص في الإجابة: " + "، ".join(missing))}


def attribute_division() -> dict:
    """تقسيم الصفات الأربعة والأحكام العقلية الثلاثة (البند ٩٥٧)."""
    return {"ok": True, "divisions": AQEEDAH_DIVISIONS, "rulings": AQEEDAH_RULINGS,
            "verdict": "٤ أقسام للصفات و٣ أحكام عقلية — ممنوع الخلط بينها"}


def classify_attribute(name: str) -> dict:
    """تحديد قسم الصفة: نفسية أم سلبية أم معنوية (البند ٩٥٧)."""
    key = _norm(name)
    for division, items in AQEEDAH_DIVISIONS.items():
        if any(_norm(i) == key for i in items):
            return {"ok": True, "attribute": name, "division": division,
                    "verdict": f"«{name}» من الصفات {division}"}
    return {"ok": False, "attribute": name,
            "verdict": f"«{name}» مش في التقسيم المخزن — مش هصنّفها بالتخمين"}


def classify_ruling(statement: str) -> dict:
    """الحكم العقلي في حق الله والرسل: واجب أم جائز أم مستحيل (البند ٩٥٧)."""
    key = _norm(statement)
    markers = {"مستحيل": ("مستحيل", "يستحيل", "ممتنع"), "جائز": ("جائز", "يجوز", "ممكن"),
               "واجب": ("واجب", "يجب")}
    hits = [k for k, words in markers.items()
            if any(re.search(r"(?:^|[\s،.:؛])" + w + r"(?![\u0621-\u064a])", key) for w in words)]
    if len(hits) == 1:
        return {"ok": True, "ruling": hits[0], "reason": AQEEDAH_RULINGS[hits[0]],
                "verdict": f"الحكم العقلي: {hits[0]}"}
    return {"ok": False, "rulings": hits,
            "verdict": "مش قادر أحدد الحكم العقلي من الصياغة — محتاج نص أوضح"}


def tafseer_elements(ayah_id: str, bank) -> dict:
    """العناصر المقررة للآية: المعنى والسبب واللطيفة البلاغية (البند ٩٥٨)."""
    if not bank:
        return {"ok": False, "blocked": True, "state": "blocked",
                "reason": "بنك التفسير المخزن مش موجود — مش هضيف عنصرًا غير موثق",
                "verdict": "blocked: مفيش بنك تفسير"}
    for row in bank:
        if str(row.get("id")) == str(ayah_id):
            elements = {k: v for k, v in row.items()
                        if k in ("meaning", "sabab_nuzul", "balagha", "qiraat") and v}
            if not elements:
                return {"ok": False, "blocked": True, "state": "blocked",
                        "reason": "الآية موجودة بس عناصرها مش مخزونة",
                        "verdict": "blocked: العناصر ناقصة"}
            return {"ok": True, "ayah_id": ayah_id, "elements": elements,
                    "rule": "ما تتجاوزش العناصر المقررة للآية",
                    "verdict": f"{len(elements)} عنصر مقرر للآية"}
    return {"ok": False, "blocked": True, "state": "blocked",
            "reason": f"الآية {ayah_id} مش في بنك التفسير",
            "verdict": "blocked: الآية مش مخزنة"}


def tafseer_link(word: str, ayah_id: str, bank) -> dict:
    """ربط لفظ الآية بمعناه المقرر دون زيادة (البند ٩٥٨)."""
    found = tafseer_elements(ayah_id, bank)
    if not found.get("ok"):
        return {"ok": False, "blocked": True, "reason": found["reason"], "verdict": found["verdict"]}
    meaning = str(found["elements"].get("meaning", ""))
    if _norm(word) and _norm(word) in _norm(meaning):
        return {"ok": True, "word": word, "meaning": meaning,
                "verdict": f"معنى «{word}» موجود في المعنى المقرر للآية"}
    return {"ok": False, "word": word, "meaning": meaning,
            "verdict": f"معنى «{word}» مش في المقرر — ما تتوسعش فيه"}


def modern_case_verdict(text: str, curriculum) -> dict:
    """الحكم من واقعة معاصرة بالرجوع للباب والقاعدة في المقرر (البند ٩٦٢)."""
    body = _norm(text)
    if not body:
        return {"ok": False, "verdict": "مفيش نص واقعة"}
    branch = ""
    for name, words in BRANCH_MARKERS.items():
        if any(_norm(w) in body for w in words):
            branch = name
            break
    if not branch:
        return {"ok": False, "blocked": True, "state": "blocked", "branch": "",
                "reason": "الواقعة مش بتدخل تحت باب فقهي مخزن",
                "verdict": "blocked: مفيش باب مطابق في المقرر — مفيش فتوى من برّه"}
    for rule in curriculum or []:
        if rule.get("branch") == branch and any(
                _norm(w) in body for w in (rule.get("keywords") or [])):
            return {"ok": True, "branch": branch, "rule": rule.get("rule", ""),
                    "reason": rule.get("reason", ""),
                    "guide": "اكتب الحكم ثم سببه المختصر من القاعدة، بدون تخمين",
                    "verdict": f"الواقعة تحت باب {branch} والقاعدة المطابقة موجودة"}
    return {"ok": False, "blocked": True, "state": "blocked", "branch": branch,
            "reason": f"الباب {branch} موجود بس مفيش قاعدة مطابقة للواقعة",
            "verdict": "blocked: القاعدة مش مخزنة"}


def hukm_terms() -> dict:
    """تعريف الأحكام التكليفية الخمسة ودلالتها (البند ٩٦٣)."""
    return {"ok": True, "terms": HUKM_TERMS,
            "verdict": "خمسة أحكام تكليفية، وكل واحد ليه تعريف ودلالة مختلفة"}


def differentiate_hukm(a: str, b: str) -> dict:
    """الفرق بين حكمين تكليفيين في نقطتين على الأقل (البند ٩٦٣)."""
    x, y = _norm(a), _norm(b)
    key_a = next((k for k in HUKM_TERMS if _norm(k) == x), "")
    key_b = next((k for k in HUKM_TERMS if _norm(k) == y), "")
    if not key_a or not key_b:
        return {"ok": False, "verdict": "أحد المصطلحين مش من الأحكام التكليفية المخزنة"}
    if key_a == key_b:
        return {"ok": False, "verdict": "المصطلحان واحد — مفيش فرق"}
    A, B = HUKM_TERMS[key_a], HUKM_TERMS[key_b]
    points = []
    if A["talab"] != B["talab"]:
        points.append(f"الطلب {A['talab']} في {key_a} و{B['talab']} في {key_b}")
    if A["daleel"] != B["daleel"]:
        points.append(f"الدليل {A['daleel'] or 'مش محدد'} في {key_a} و{B['daleel'] or 'مش محدد'} في {key_b}")
    if A["iqab"] != B["iqab"]:
        points.append("العقاب على الترك في أحدهما دون الآخر")
    if A["thawab"] != B["thawab"]:
        points.append("الثواب على الفعل في أحدهما دون الآخر")
    return {"ok": bool(points), "points": points,
            "verdict": (f"الفرق بين {key_a} و{key_b}: " + " / ".join(points)
                        if points else "مفيش فرق مخزون بين المصطلحين")}


def hukm_changes_with_arid(term: str, arid: str) -> dict:
    """تغيّر صفة الفعل بحسب العارض (البند ٩٦٣)."""
    key = next((k for k in HUKM_TERMS if _norm(k) == _norm(term)), "")
    if not key:
        return {"ok": False, "verdict": "المصطلح مش من الأحكام التكليفية"}
    if not str(arid or "").strip():
        return {"ok": False, "verdict": "مفيش عارض مذكور — الحكم على أصله"}
    return {"ok": True, "base": key, "arid": arid,
            "guide": "اذكر الحكم الأصلي أولًا، ثم الحكم مع العارض، ثم السبب",
            "verdict": f"{key} في أصله، وبيتغير حكمه مع: {arid}"}
