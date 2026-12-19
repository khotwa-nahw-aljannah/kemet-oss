"""تحليل المسائل الشرعية (chatgpt batch 03 medium): مقارنة الروايات، تحليل المسألة الفقهية،
شجرة الأحكام، مصنف التعريفات، تحليل النص الشرعي، تمييز الدلالة، مناقشة المسائل، تدريب تخريج
الفروع، وبطاقة المسألة.

بنود: ١٨٢، ١٨٣، ١٨٤، ١٨٥، ١٨٦، ١٨٧، ١٨٨، ١٨٩، ١٩٠.
"""
from __future__ import annotations

import re

DALALA = {"منطوق": "ما دل عليه اللفظ في محل النطق",
          "مفهوم": "ما دل عليه اللفظ خارج محل النطق",
          "عام": "يشمل أفراده بلا حصر", "خاص": "مقيد ببعض الأفراد"}


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def qiraat_compare(first: str, second: str, differences) -> dict:
    """١٨٢: مقارنة روايتين — الفرق يتقال بالرواية مش بالحكم على إحداهما."""
    a, b = _w(first), _w(second)
    diffs = _list(differences)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج اسم الروايتين"}
    if not diffs:
        return {"ok": False, "verdict": "محتاج مواضع الفرق بينهم"}
    return {"ok": True, "first": a, "second": b, "differences": diffs,
            "rule": "كل رواية متواترة تُحترم — مفيش ترجيح بلا دليل",
            "verdict": f"{len(diffs)} فرق بين {a} و{b}"}


def fiqh_issue_analysis(issue: str, ruling: str = "", evidence: str = "",
                        conditions=None) -> dict:
    """١٨٣: تحليل مسألة فقهية — الحكم والدليل والشروط، والناقص يتقال صريحًا."""
    i = _w(issue)
    if not i:
        return {"ok": False, "verdict": "محتاج نص المسألة"}
    r, e = _w(ruling), _w(evidence)
    cs = _list(conditions)
    missing = []
    if not r:
        missing.append("الحكم")
    if not e:
        missing.append("الدليل")
    if not cs:
        missing.append("الشروط")
    if missing:
        return {"ok": True, "complete": False, "missing": missing,
                "verdict": "المسألة ناقصة: " + "، ".join(missing) + " — مش هحكم بلا دليل"}
    return {"ok": True, "complete": True, "issue": i, "ruling": r, "evidence": e,
            "conditions": cs, "verdict": f"{i}: {r} — بدليل و{len(cs)} شرط"}


def rulings_tree(root: str, branches) -> dict:
    """١٨٤: شجرة أحكام — كل فرع مرتبط بأصله، والفرع بلا أصل مرفوض."""
    r = _w(root)
    if not r:
        return {"ok": False, "verdict": "محتاج أصل الشجرة (القاعدة الأم)"}
    rows = []
    for b in branches or []:
        if isinstance(b, dict):
            name = _w(b.get("name") or b.get("branch"))
            parent = _w(b.get("parent")) or r
        else:
            name, parent = _w(b), r
        if not name:
            continue
        rows.append({"branch": name, "parent": parent})
    if not rows:
        return {"ok": False, "verdict": "محتاج فروع الشجرة"}
    orphans = [x["branch"] for x in rows if x["parent"] not in {r} | {y["branch"] for y in rows}]
    return {"ok": True, "root": r, "branches": rows, "orphans": orphans,
            "verdict": f"{len(rows)} فرع" + (f"، و{len(orphans)} بلا أصل" if orphans else "")}


def definitions_index(terms) -> dict:
    """١٨٥: مصنف التعريفات — تعريف بمصدره، والتعريف بلا مصدر يفضل غير معتمد."""
    rows = []
    for t in terms or []:
        if not isinstance(t, dict):
            continue
        term = _w(t.get("term"))
        definition = _w(t.get("definition"))
        source = _w(t.get("source"))
        if not term:
            continue
        rows.append({"term": term, "definition": definition, "source": source,
                     "approved": bool(definition) and bool(source)})
    if not rows:
        return {"ok": False, "verdict": "محتاج مصطلحات بتعريفاتها"}
    pending = [r["term"] for r in rows if not r["approved"]]
    return {"ok": True, "terms": rows, "pending": pending,
            "verdict": f"{len(rows)} مصطلح، و{len(pending)} بلا مصدر"}


def sharia_text_analysis(text: str, elements=None) -> dict:
    """١٨٦: تحليل نص شرعي — أمر/نهي/عام/خاص، وكل وسم لازمه موضع من النص."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج نص النص الشرعي"}
    tags = []
    for e in elements or []:
        if isinstance(e, dict):
            kind = _w(e.get("kind"))
            quote = _w(e.get("quote"))
        else:
            kind, quote = _w(e), ""
        if not kind:
            continue
        if quote and quote not in t:
            return {"ok": False, "verdict": f"الموضع «{quote}» مش موجود في النص"}
        tags.append({"kind": kind, "quote": quote})
    if not tags:
        return {"ok": True, "tags": [], "text": t,
                "verdict": "النص جاهز للتحليل — محتاج وسوم الأمر والنهي والعام والخاص"}
    return {"ok": True, "text": t, "tags": tags,
            "verdict": f"{len(tags)} وسم مسنود بموضعه في النص"}


def dalala_distinction(word: str, kinds) -> dict:
    """١٨٧: تمييز الدلالة — منطوق ومفهوم وعام وخاص، بلا خلط بينهم."""
    w = _w(word)
    ks = _list(kinds)
    if not w:
        return {"ok": False, "verdict": "محتاج اللفظ"}
    if not ks:
        return {"ok": False, "verdict": "محتاج نوع الدلالة"}
    unknown = [k for k in ks if k not in DALALA]
    if unknown:
        return {"ok": False, "verdict": "دلالة غير معروفة: " + "، ".join(unknown)}
    return {"ok": True, "word": w,
            "meanings": [{"kind": k, "meaning": DALALA[k]} for k in ks],
            "verdict": " / ".join(f"{k}: {DALALA[k]}" for k in ks)}


def issues_discussion(issue: str, positions) -> dict:
    """١٨٨: مناقشة المسائل — كل قول بدليله، ومفيش ترجيح بلا مرجح."""
    i = _w(issue)
    if not i:
        return {"ok": False, "verdict": "محتاج المسألة"}
    rows = []
    for p in positions or []:
        if not isinstance(p, dict):
            continue
        say = _w(p.get("position"))
        ev = _w(p.get("evidence"))
        if not say:
            continue
        rows.append({"position": say, "evidence": ev, "supported": bool(ev)})
    if not rows:
        return {"ok": False, "verdict": "محتاج الأقوال"}
    weak = [r["position"] for r in rows if not r["supported"]]
    return {"ok": True, "issue": i, "positions": rows, "unsupported": weak,
            "verdict": (f"{len(rows)} قول، و{len(weak)} بلا دليل — مفيش ترجيح ليهم"
                        if weak else f"{len(rows)} قول كلهم بدليل")}


def takhrij_branches(origin: str, branches) -> dict:
    """١٨٩: تدريب تخريج الفروع على الأصل الجامع."""
    o = _w(origin)
    bs = _list(branches)
    if not o:
        return {"ok": False, "verdict": "محتاج الأصل أو العلة الجامعة"}
    if not bs:
        return {"ok": False, "verdict": "محتاج الفروع"}
    return {"ok": True, "origin": o, "branches": bs,
            "rule": "الفرع يلتحق بالأصل بعلة مش بالشبه اللفظي",
            "verdict": f"{len(bs)} فرع على أصل «{o}»"}


def issue_card(issue: str, ruling: str, evidence: str = "", conditions=None,
               exceptions=None) -> dict:
    """١٩٠: بطاقة مسألة — حكم ودليل وشروط واستثناءات في بطاقة واحدة."""
    i, r, e = _w(issue), _w(ruling), _w(evidence)
    if not i or not r or not e:
        return {"ok": False, "verdict": "البطاقة محتاجة المسألة والحكم والدليل"}
    cs = _list(conditions)
    ex = _list(exceptions)
    return {"ok": True, "card": {"issue": i, "ruling": r, "evidence": e,
                                 "conditions": cs, "exceptions": ex},
            "verdict": f"بطاقة «{i}»: {r} — دليل و{len(cs)} شرط و{len(ex)} استثناء"}
