"""أدوات مساعدة عامة (gemini batch 01 medium): مقارنة مكتبتين برمجيتين، لوحات ألوان،
شرح الإدخال والإخراج، إعادة صياغة سؤال غامض، مقارنة أنواع البيانات، مقترحات العناوين،
بريف بسيط لبطاقة أو ملصق، قراءة مخرجات البرنامج، عناصر بصرية بسيطة، وفحص توفر أداة.

بنود: ١٠٦، ١٠٧، ١١١، ١١٢، ١١٧، ١١٨، ١٢٤، ١٣٢، ١٣٣، ١٣٩.
"""
from __future__ import annotations

import colorsys
import re

SCHEMES = {"تناظري": (0, 25, -25, 50, -50), "متضاد": (0, 180, 150, 210, 30),
           "أحادي": (0, 8, -8, 16, -16)}

TYPE_TABLE = {
    "int": ("عدد صحيح", "٢٠ طالبًا", "العدّ والأعداد الكاملة"),
    "float": ("عدد عشري", "٧٥٫٥ درجة", "القياسات والنسب"),
    "str": ("نص", "«الطهارة»", "الكلمات والرموز"),
    "bool": ("صح/خطأ", "True", "القرارات الشرطية"),
    "list": ("قائمة", "[١، ٢، ٣]", "مجموعة عناصر بالترتيب"),
    "dict": ("قاموس", "{«الاسم»: «أحمد»}", "ربط مفتاح بقيمة"),
}

VAGUE = ("حاجة", "كذا", "هو", "شوية", "برضو", "الحاجات دي")


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def compare_libraries(first: str, second: str, criteria) -> dict:
    """١٠٦: مقارنة مكتبتين أو دالتين على معايير محددة، والمعيار غير المعروف يفضل «مش متأكد»."""
    a, b = _w(first), _w(second)
    cs = _list(criteria)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج اسم المكتبتين"}
    if not cs:
        return {"ok": False, "verdict": "محتاج معايير المقارنة — مقارنة بلا معيار رأي مش تحليل"}
    rows = [{"criterion": c, "first": "مش متأكد", "second": "مش متأكد"} for c in cs]
    return {"ok": True, "first": a, "second": b, "rows": rows,
            "rule": "أي خلية بلا دليل تفضل «مش متأكد» — مفيش تخمين",
            "verdict": f"مقارنة {a} و{b} على {len(cs)} معيار، والمحتاج دليل يتسجل"}


def palette(base: str, scheme: str = "تناظري") -> dict:
    """١٠٧: توليد لوحة ألوان متناسقة من لون أساسي، بأكواد hex قابلة للاستخدام."""
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", _w(base))
    if not m:
        return {"ok": False, "verdict": "اللون الأساسي لازم يكون hex من ٦ خانات"}
    sc = _w(scheme)
    if sc not in SCHEMES:
        return {"ok": False, "verdict": "نظام الألوان لازم: " + "، ".join(SCHEMES)}
    r, g, bl = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, bl)
    colors = []
    for shift in SCHEMES[sc]:
        hh = (h + shift / 360.0) % 1.0
        rr, gg, bb = colorsys.hls_to_rgb(hh, min(1.0, max(0.0, l)), s)
        colors.append("#%02X%02X%02X" % (round(rr * 255), round(gg * 255), round(bb * 255)))
    return {"ok": True, "base": "#" + m.group(1).upper(), "scheme": sc, "colors": colors,
            "verdict": f"لوحة {sc} من {len(colors)} لون"}


def explain_io(program: str, inputs, outputs) -> dict:
    """١١١: شرح الإدخال والإخراج — إيه اللي بيدخل، وإيه اللي بيطلع، والفرق بينهم."""
    p = _w(program)
    ins = _list(inputs)
    outs = _list(outputs)
    if not p:
        return {"ok": False, "verdict": "محتاج اسم البرنامج أو الفكرة"}
    if not ins or not outs:
        return {"ok": False, "verdict": "محتاج المدخلات والمخرجات الاتنين"}
    return {"ok": True, "program": p, "inputs": ins, "outputs": outs,
            "rule": "الإدخال من المستخدم، والإخراج عرض للنتيجة — مش العكس",
            "verdict": f"{len(ins)} مدخل و{len(outs)} مخرج"}


def clarify_question(question: str) -> dict:
    """١١٢: إعادة صياغة سؤال غامض — لو الغموض في صميمه، الدالة بتسأل بدل ما تخمّن."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    vague = [v for v in VAGUE
             if re.search(rf"(?<![\u0621-\u064a])ال?{re.escape(v)}(?![\u0621-\u064a])", q)]
    short = len(q.split()) < 4
    if vague or short:
        return {"ok": True, "clear": False, "vague_words": vague,
                "ask": "تقصد إيه بالظبط؟ حدد الموضوع والمطلوب",
                "verdict": "السؤال غامض — محتاج توضيح قبل الإجابة"}
    return {"ok": True, "clear": True, "question": q,
            "verdict": "السؤال واضح كفاية للإجابة"}


def compare_types(types) -> dict:
    """١١٧: مقارنة أنواع البيانات الأساسية ومتى يُستخدم كل نوع."""
    ts = _list(types)
    if not ts:
        return {"ok": False, "verdict": "محتاج أنواع البيانات اللي هتقارنها"}
    unknown = [t for t in ts if t.lower() not in TYPE_TABLE]
    if unknown:
        return {"ok": False, "unknown": unknown,
                "verdict": "أنواع مش في الجدول: " + "، ".join(unknown)}
    rows = [{"type": t.lower(), "name": TYPE_TABLE[t.lower()][0],
             "example": TYPE_TABLE[t.lower()][1], "use": TYPE_TABLE[t.lower()][2]} for t in ts]
    return {"ok": True, "rows": rows, "verdict": f"{len(rows)} نوع بمثال واستخدام"}


def title_ideas(topic: str, candidates) -> dict:
    """١١٨: مقترحات عناوين — عنوان قصير فيه الموضوع، ومفيش مبالغة أو إغراء."""
    t = _w(topic)
    cs = _list(candidates)
    if not t:
        return {"ok": False, "verdict": "محتاج موضوع العنوان"}
    if not cs:
        return {"ok": False, "verdict": "محتاج عناوين مقترحة أقيّمها"}
    hype = ("أخطر", "مذهل", "لن تتخيل", "سر خطير", "صادم")
    ok, rejected = [], []
    for c in cs:
        words = len(c.split())
        if words > 8 or t not in c or any(h in c for h in hype):
            rejected.append(c)
        else:
            ok.append(c)
    return {"ok": True, "titles": ok, "rejected": rejected,
            "rule": "٨ كلمات على الأكثر، الموضوع موجود، وبلا مبالغة",
            "verdict": f"{len(ok)} عنوان مقبول، و{len(rejected)} مرفوض"}


def card_brief(kind: str, text: str, max_chars: int = 60) -> dict:
    """١٢٤: بريف بسيط لبطاقة أو ملصق — نص قصير وتكوين من سطرين."""
    k = _w(kind)
    tx = _w(text)
    if k not in ("بطاقة", "ملصق"):
        return {"ok": False, "verdict": "النوع لازم بطاقة أو ملصق"}
    if not tx:
        return {"ok": False, "verdict": "محتاج نص البطاقة"}
    if len(tx) > int(max_chars):
        return {"ok": False, "chars": len(tx),
                "verdict": f"النص أطول من {max_chars} حرف — اختصره الأول"}
    return {"ok": True, "kind": k, "text": tx, "chars": len(tx),
            "layout": ["عنوان سطر واحد", "سطر مساند قصير", "مساحة بيضاء حوالين النص"],
            "verdict": f"بريف {k} جاهز: {len(tx)} حرف"}


def read_program_output(output: str) -> dict:
    """١٣٢: تدريب على قراءة مخرجات البرنامج — نوع المخرج، وفيه خطأ ولا لأ."""
    o = _w(output)
    if not o:
        return {"ok": False, "verdict": "محتاج المخرج اللي عايز تقراه"}
    low = o.lower()
    is_error = any(k in low for k in ("traceback", "error", "exception", "خطأ"))
    if o.startswith("[") and o.endswith("]"):
        shape = "قائمة"
    elif o.startswith("{") and o.endswith("}"):
        shape = "قاموس"
    elif re.fullmatch(r"-?\d+(\.\d+)?", o):
        shape = "رقم"
    else:
        shape = "نص"
    return {"ok": True, "shape": shape, "is_error": is_error,
            "verdict": ("المخرج فيه خطأ — اقره من الآخر للأول" if is_error
                        else f"المخرج سليم وشكله {shape}")}


def visual_elements(theme: str, elements) -> dict:
    """١٣٣: عناصر بصرية بسيطة لخلفية — ٣ عناصر على الأكثر وبلا زحمة نص."""
    th = _w(theme)
    es = _list(elements)
    if not th:
        return {"ok": False, "verdict": "محتاج موضوع التصميم"}
    if not es:
        return {"ok": False, "verdict": "محتاج العناصر المقترحة"}
    if len(es) > 3:
        return {"ok": False, "too_many": es[3:],
                "verdict": "أكتر من ٣ عناصر بيزحم التصميم — شيل الزيادة"}
    long_text = [e for e in es if len(e.split()) > 6]
    if long_text:
        return {"ok": False, "text_heavy": long_text,
                "verdict": "عنصر فيه كلام كتير — الخلفية للشكل مش للنص"}
    return {"ok": True, "theme": th, "elements": es,
            "verdict": f"{len(es)} عنصر بسيط على موضوع {th}"}


def availability_check(tool_name: str, source: str = "", checked_at: str = "",
                       free_claim: bool = False) -> dict:
    """١٣٩: فحص توفر أداة أو خدمة — بلا مصدر وتاريخ يفضل «مش متأكد» مش ادعاء."""
    t = _w(tool_name)
    if not t:
        return {"ok": False, "verdict": "محتاج اسم الأداة أو الخدمة"}
    s, d = _w(source), _w(checked_at)
    if not s or not d:
        return {"ok": True, "tool": t, "known": False,
                "verdict": "التوفر مش متأكد — محتاج مصدر وتاريخ فحص"}
    return {"ok": True, "tool": t, "known": True, "source": s, "checked_at": d,
            "free": bool(free_claim),
            "verdict": f"التوفر متأكد من {s} بتاريخ {d}"}
