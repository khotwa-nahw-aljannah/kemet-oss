"""ألعاب تعليمية (chatgpt batch 05 medium): بطولة تعاونية، مغامرة أبواب العلم، المزاد المعرفي،
سباق بناء البرهان، صندوق المفاجآت، محقق المعرفة، مبارزة التعريفات، مسرح الأدوار، الدقيقة
الصامتة، حارس بوابة الفريق، مملكة المفاهيم، المنافسة ضد الرقم السابق، القائد المتناوب، اكتشاف
القاعدة، المهمة ذات النهايات المتعددة، اتحاد الفصول، لغز المصطلح المفقود، إنقاذ المكتبة،
المعلم الخفي، وجولة الثقافة العامة.

بنود: ٤٦٦–٤٨٥ (chatgpt 05). القاعدة: اللعب للتعلم، مفيش مقارنة مهينة بين الطلاب، والنتيجة
داخل المنهج.
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def team_quiz(teams, questions) -> dict:
    """٤٦٦: بطولة تعاونية — النتيجة للفريق والمجموع مش ترتيب أفراد."""
    ts = _list(teams)
    qs = _list(questions)
    if not ts:
        return {"ok": False, "verdict": "محتاج فرق البطولة"}
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة البطولة"}
    return {"ok": True, "teams": ts, "questions": len(qs),
            "rule": "الدرجة للفريق — مفيش ترتيب أفراد ولا مقارنة",
            "verdict": f"{len(ts)} فريق على {len(qs)} سؤال"}


def knowledge_path(door: str, unlocked: bool, required=None) -> dict:
    """٤٦٧: مغامرة أبواب العلم — الباب ما يفتحش قبل شروطه."""
    d = _w(door)
    if not d:
        return {"ok": False, "verdict": "محتاج اسم الباب"}
    req = _list(required)
    if not unlocked and not req:
        return {"ok": True, "open": False,
                "verdict": f"باب {d} مقفول — محتاج شروط فتح واضحة"}
    return {"ok": True, "door": d, "open": bool(unlocked), "requirements": req,
            "verdict": (f"باب {d} مفتوح" if unlocked
                        else f"باب {d} مقفول لحد: {'، '.join(req)}")}


def knowledge_auction(bids) -> dict:
    """٤٦٨: المزاد المعرفي — نقاط بتتصرف على أسئلة، والفايز بيفسر مش بياخد درجة."""
    rows = []
    for b in bids or []:
        if not isinstance(b, dict):
            continue
        player = _w(b.get("player"))
        try:
            points = int(b.get("points") or 0)
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "النقاط لازم رقم"}
        if player and points > 0:
            rows.append({"player": player, "points": points})
    if not rows:
        return {"ok": False, "verdict": "محتاج مزايدات صحيحة"}
    top = max(rows, key=lambda r: r["points"])
    return {"ok": True, "winner": top["player"], "points": top["points"],
            "rule": "الفايز يشرح إجابته — المزاد للشرح مش للدرجة",
            "verdict": f"{top['player']} فاز بـ{top['points']} نقطة"}


def proof_race(steps, seconds: int = 60) -> dict:
    """٤٦٩: سباق بناء البرهان — خطوات مرتبة في وقت محدد."""
    st = _list(steps)
    if len(st) < 2:
        return {"ok": False, "verdict": "محتاج خطوتين على الأقل"}
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الثواني لازم رقم"}
    if s < 10:
        return {"ok": False, "verdict": "الوقت قصير جدًا — ١٠ ثانية على الأقل"}
    return {"ok": True, "steps": st, "seconds": s,
            "per_step": round(s / len(st), 1),
            "verdict": f"{len(st)} خطوة في {s} ثانية"}


def surprise_box(items, in_curriculum: bool = True) -> dict:
    """٤٧٠: صندوق المفاجآت — مفاجأة داخل المنهج، مش موضوع بره المقرر."""
    its = _list(items)
    if not its:
        return {"ok": False, "verdict": "محتاج عناصر الصندوق"}
    if not in_curriculum:
        return {"ok": False, "verdict": "عنصر بره المنهج — ما يدخلش الصندوق"}
    return {"ok": True, "items": its, "verdict": f"صندوق فيه {len(its)} عنصر من المنهج"}


def knowledge_detective(clues, answer: str = "") -> dict:
    """٤٧١: محقق المعرفة — يجمع القرائن ويوصل للمصطلح."""
    cs = _list(clues)
    if not cs:
        return {"ok": False, "verdict": "محتاج قرائن"}
    a = _w(answer)
    if not a:
        return {"ok": True, "clues": cs, "verdict": f"{len(cs)} قرينة — محتاج الإجابة"}
    hit = [c for c in cs if a in c or c in a]
    return {"ok": True, "clues": cs, "answer": a, "matched": len(hit),
            "verdict": f"الإجابة مسنودة بـ{len(hit)} قرينة"}


def definition_duel(first: str, second: str, chosen: str = "") -> dict:
    """٤٧٢: مبارزة التعريفات — الطالب يختار التعريف الأدق ويعلل."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج التعريفين"}
    c = _w(chosen)
    if not c:
        return {"ok": True, "first": a, "second": b,
                "verdict": "اختار التعريف الأدق وعلّل"}
    if c not in (a, b):
        return {"ok": False, "verdict": "الاختيار لازم يكون واحد من التعريفين"}
    return {"ok": True, "chosen": c, "verdict": "الاختيار مسجل — محتاج التعليل"}


def role_play(roles, topic: str = "") -> dict:
    """٤٧٣: مسرح الأدوار العلمية — دور لكل طالب في مناقشة موضوع."""
    rs = _list(roles)
    if not rs:
        return {"ok": False, "verdict": "محتاج الأدوار"}
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج موضوع المسرح"}
    return {"ok": True, "roles": rs, "topic": t,
            "verdict": f"{len(rs)} دور على موضوع {t}"}


def silent_minute(topic: str, seconds: int = 60) -> dict:
    """٤٧٤: تحدي الدقيقة الصامتة — كتابة بلا كلام ولا مساعدة."""
    t = _w(topic)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الثواني لازم رقم"}
    if s < 20:
        return {"ok": False, "verdict": "الوقت قصير — ٢٠ ثانية على الأقل"}
    return {"ok": True, "topic": t, "seconds": s,
            "rule": "بلا كلام وبلا مساعدة — كتابة بس",
            "verdict": f"دقيقة صامتة على {t}"}


def team_gate(answers, gate_question: str = "") -> dict:
    """٤٧٥: حارس بوابة الفريق — الفريق ما يعديش غير لما الكل يجيب."""
    ans = _list(answers)
    g = _w(gate_question)
    if not g:
        return {"ok": False, "verdict": "محتاج سؤال البوابة"}
    if not ans:
        return {"ok": True, "passed": False,
                "verdict": "محدش جاوب — البوابة مقفولة"}
    return {"ok": True, "passed": True, "gate": g, "answers": ans,
            "verdict": f"البوابة اتفتحت بـ{len(ans)} إجابة"}


def concept_kingdom(concepts, links) -> dict:
    """٤٧٦: مملكة المفاهيم — كل مفهوم مرتبط بمفهوم تاني بعلاقة."""
    cs = _list(concepts)
    if not cs:
        return {"ok": False, "verdict": "محتاج المفاهيم"}
    ls = []
    for l in links or []:
        if isinstance(l, dict) and _w(l.get("from")) and _w(l.get("to")):
            ls.append({"from": _w(l.get("from")), "to": _w(l.get("to")),
                       "relation": _w(l.get("relation"))})
    if not ls:
        return {"ok": False, "verdict": "محتاج روابط بين المفاهيم"}
    orphan = [c for c in cs if not any(c in (l["from"], l["to"]) for l in ls)]
    return {"ok": True, "concepts": cs, "links": ls, "orphans": orphan,
            "verdict": f"{len(cs)} مفهوم و{len(ls)} رابط" +
                       (f"، و{len(orphan)} بلا رابط" if orphan else "")}


def beat_your_record(previous: float, current: float) -> dict:
    """٤٧٧: المنافسة ضد الرقم السابق — المقارنة مع نفسك مش مع غيرك."""
    try:
        p, c = float(previous), float(current)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "النتايج لازم أرقام"}
    diff = round(c - p, 1)
    return {"ok": True, "previous": p, "current": c, "diff": diff,
            "improved": diff > 0,
            "verdict": ("كسرت رقمك" if diff > 0 else "زي رقمك" if diff == 0
                        else f"فاضل {abs(diff)} عن رقمك")}


def rotating_leader(members, rounds: int = 3) -> dict:
    """٤٧٨: القائد المتناوب — كل طالب يقود جولة."""
    ms = _list(members)
    if not ms:
        return {"ok": False, "verdict": "محتاج أعضاء المجموعة"}
    try:
        r = int(rounds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الجولات لازم رقم"}
    if r < 1:
        return {"ok": False, "verdict": "عدد الجولات لازم موجب"}
    plan = [{"round": i + 1, "leader": ms[i % len(ms)]} for i in range(r)]
    return {"ok": True, "plan": plan,
            "verdict": f"{r} جولة بقادة متناوبين من {len(ms)} عضو"}


def discover_rule(examples, rule: str = "") -> dict:
    """٤٧٩: لعبة اكتشاف القاعدة — الطالب يستنتج القاعدة من أمثلة."""
    ex = _list(examples)
    if len(ex) < 2:
        return {"ok": False, "verdict": "محتاج مثالين على الأقل"}
    r = _w(rule)
    if not r:
        return {"ok": True, "examples": ex,
                "verdict": f"{len(ex)} مثال — استنتج القاعدة"}
    return {"ok": True, "examples": ex, "rule": r,
            "verdict": "القاعدة المستنتجة اتسجلت للمقارنة بالكتاب"}


def multi_ending_mission(scenario: str, choices) -> dict:
    """٤٨٠: مهمة ذات نهايات متعددة — كل اختيار له نتيجة وقاعدة."""
    s = _w(scenario)
    if not s:
        return {"ok": False, "verdict": "محتاج سيناريو المهمة"}
    rows = []
    for c in choices or []:
        if isinstance(c, dict) and _w(c.get("choice")):
            rows.append({"choice": _w(c.get("choice")), "ending": _w(c.get("ending")),
                         "rule": _w(c.get("rule"))})
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج اختيارين على الأقل"}
    return {"ok": True, "scenario": s, "choices": rows,
            "verdict": f"{len(rows)} نهاية حسب الاختيار"}


def class_union(classes, task: str = "") -> dict:
    """٤٨١: اتحاد الفصول — مهمة مشتركة بين فصول بتوزيع أدوار."""
    cs = _list(classes)
    if len(cs) < 2:
        return {"ok": False, "verdict": "محتاج فصلين على الأقل"}
    t = _w(task)
    if not t:
        return {"ok": False, "verdict": "محتاج المهمة المشتركة"}
    return {"ok": True, "classes": cs, "task": t,
            "verdict": f"{len(cs)} فصل في مهمة واحدة: {t}"}


def missing_term(sentence: str, term: str = "") -> dict:
    """٤٨٢: لغز المصطلح المفقود — جملة ناقصة ومصطلح واحد هو الحل."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "verdict": "محتاج الجملة"}
    t = _w(term)
    if not t:
        return {"ok": True, "sentence": s, "verdict": "الجملة جاهزة — محتاج المصطلح"}
    if t not in s:
        return {"ok": False, "verdict": "المصطلح مش موجود في الجملة — مش هو الحل"}
    return {"ok": True, "sentence": s.replace(t, "____"), "answer": t,
            "verdict": "اللغز جاهز بفراغ واحد"}


def library_rescue(books, missing) -> dict:
    """٤٨٣: مهمة إنقاذ المكتبة — ترتيب الكتب الناقصة وإرجاعها لمكانها."""
    bs = _list(books)
    ms = _list(missing)
    if not bs:
        return {"ok": False, "verdict": "محتاج قائمة الكتب"}
    if not ms:
        return {"ok": True, "rescued": [], "verdict": "مفيش كتب ناقصة"}
    found = [m for m in ms if m in bs]
    lost = [m for m in ms if m not in bs]
    return {"ok": True, "rescued": found, "lost": lost,
            "verdict": f"اتلقى {len(found)} من {len(ms)}" +
                       (f"، و{len(lost)} لسه ناقص" if lost else "")}


def hidden_teacher(question: str, hints) -> dict:
    """٤٨٤: تحدي المعلم الخفي — تلميحات متدرجة بلا كشف الإجابة."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    hs = _list(hints)
    if not hs:
        return {"ok": False, "verdict": "محتاج تلميحات متدرجة"}
    if any(_w(h).strip() == q for h in hs):
        return {"ok": False, "verdict": "تلميح بيكشف السؤال نفسه — مرفوض"}
    return {"ok": True, "question": q, "hints": hs,
            "verdict": f"{len(hs)} تلميح متدرج بلا كشف"}


def general_knowledge_round(questions, categories=None) -> dict:
    """٤٨٥: جولة الثقافة العامة — أسئلة متنوعة بلا درجات دراسية."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة الجولة"}
    cs = _list(categories)
    return {"ok": True, "questions": qs, "categories": cs,
            "rule": "جولة للتنويع بلا درجات ولا مقارنة",
            "verdict": f"جولة من {len(qs)} سؤال" +
                       (f" في {len(cs)} مجال" if cs else "")}
