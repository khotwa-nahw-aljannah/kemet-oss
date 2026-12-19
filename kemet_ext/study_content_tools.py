"""أدوات محتوى ودراسة عامة (gemini batch 01 medium): إكمال العبارات، الشرح للغير،
الفكرة الفرعية لكل فقرة، مراجعة وحدة كاملة، العبر من نص، أسئلة التحدي للمتفوقين،
أصل تسمية المصطلح، حوار تعليمي من فكرة، مقارنة طرق التدوين، تنويع أنشطة المراجعة،
اختبار السرعة، ختام الجلسة، تحليل فشل الحل، قوالب الردود، مقارنة صياغتين،
العودة بعد انقطاع، قائمة المصادر، خطة يوم الإجازة، تصفية الملاحظات، والهدف الشهري.

بنود: ١٠٩، ١١٤، ١١٥، ١٢١، ١٢٦، ١٢٨، ١٣٠، ١٣١، ١٣٤، ١٣٥، ١٣٦، ١٣٧، ١٣٨،
١٤٠، ١٤٢، ١٤٣، ١٤٤، ١٤٦، ١٤٧، ١٤٨، ١٥٠.
"""
from __future__ import annotations

import re

MODES = ("شرح", "أسئلة قصيرة", "بطاقات", "تلخيص", "حل مسائل", "تسميع", "مقارنة")


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def fill_blanks(statement: str, blanks) -> dict:
    """١٠٩: تدريب إكمال العبارات الناقصة بمصطلح محوري واحد لكل فراغ."""
    text = _w(statement)
    terms = _list(blanks)
    if not text or not terms:
        return {"ok": False, "verdict": "محتاج العبارة والمصطلحات اللي هتتشال"}
    prompt = text
    for t in terms:
        prompt = re.sub(re.escape(t), "____", prompt, count=1)
    if "____" not in prompt:
        return {"ok": False, "verdict": "المصطلحات مش موجودة في العبارة — مش هخترع فراغ"}
    return {"ok": True, "prompt": prompt, "answers": terms,
            "rule": "فراغ لكل مصطلح، والإجابة من نص الدرس",
            "verdict": f"{len(terms)} فراغ جاهز"}


def teach_back(prompt: str, explanation: str, must_include=()) -> dict:
    """١١٥: اختبار الشرح للغير — الفكرة توصل بكلمات الطالب بلا مصطلحات غامضة."""
    p, e = _w(prompt), _w(explanation)
    need = _list(must_include)
    if not p:
        return {"ok": False, "verdict": "محتاج الفكرة اللي هتتشرح"}
    if not e:
        return {"ok": False, "verdict": "محتاج شرحك انت للفكرة الأول"}
    missing = [n for n in need if n not in e]
    words = len(e.split())
    clear = words <= 120 and not missing
    return {"ok": True, "covered": [n for n in need if n in e], "missing": missing,
            "words": words, "clear": clear,
            "verdict": ("الشرح واضح وكافي" if clear
                        else "ناقص: " + "، ".join(missing) if missing
                        else "الشرح طويل — اختصره")}


def paragraph_ideas(paragraphs, ideas) -> dict:
    """١٢١: فكرة فرعية واحدة لكل فقرة، وممنوع دمج فقرتين في فكرة."""
    paras = _list(paragraphs)
    ids = _list(ideas)
    if not paras or not ids:
        return {"ok": False, "verdict": "محتاج الفقرات وفكرة كل فقرة"}
    if len(ids) != len(paras):
        return {"ok": False, "verdict": "عدد الأفكار لازم يساوي عدد الفقرات — مفيش دمج"}
    return {"ok": True, "pairs": [{"paragraph": i + 1, "idea": t} for i, t in enumerate(ids)],
            "verdict": f"{len(paras)} فقرة وفكرة مستقلة لكل واحدة"}


def unit_review_questions(unit: str, lessons, per_lesson: int = 2) -> dict:
    """١٢٦: أسئلة مراجعة شاملة تغطي كل دروس الوحدة مش درس واحد."""
    u = _w(unit)
    ls = _list(lessons)
    if not u or not ls:
        return {"ok": False, "verdict": "محتاج اسم الوحدة ودروسها"}
    if per_lesson < 1:
        return {"ok": False, "verdict": "عدد الأسئلة لكل درس لازم يكون ١ على الأقل"}
    plan = [{"lesson": l, "questions": per_lesson} for l in ls]
    return {"ok": True, "unit": u, "plan": plan, "total": per_lesson * len(ls),
            "rule": "كل درس له أسئلته — مفيش درس من غير تغطية",
            "verdict": f"{per_lesson * len(ls)} سؤال على {len(ls)} درس"}


def lessons_from_text(text: str, lessons, evidence_required: bool = True) -> dict:
    """١٣٦: استخراج العبر من نص أو قصة، وكل عبرة لازم ليها موضع في النص."""
    t = _w(text)
    ls = _list(lessons)
    if not t:
        return {"ok": False, "verdict": "محتاج النص أو القصة"}
    if not ls:
        return {"ok": False, "verdict": "محتاج العبر اللي طلعت منها"}
    unbacked = [l for l in ls if l not in t]
    if evidence_required and unbacked:
        return {"ok": False, "unsupported": unbacked,
                "verdict": "عبر مش مسنودة بنص القصة — مش هتتحسب"}
    return {"ok": True, "lessons": ls, "verdict": f"{len(ls)} عبرة مستخرجة من النص"}


def challenge_questions(topic: str, base_questions, depth: str = "why") -> dict:
    """١٤٢: أسئلة تحدي للمتفوقين — عمق (ليه/إزاي/حالة حدية) مش أرقام أكبر."""
    t = _w(topic)
    base = _list(base_questions)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    if not base:
        return {"ok": False, "verdict": "محتاج الأسئلة العادية الأول عشان التحدي يبني عليها"}
    kinds = {"why": "ليه كده ومش العكس؟", "how": "إزاي تطبقها في حالة جديدة؟",
             "edge": "إيه الحالة الحدية اللي بتكسر القاعدة؟"}
    if depth not in kinds:
        return {"ok": False, "verdict": "نوع التحدي لازم why أو how أو edge"}
    items = [{"base": q, "challenge": f"{kinds[depth]} ({q})"} for q in base]
    return {"ok": True, "topic": t, "depth": depth, "items": items,
            "rule": "التحدي في العمق مش في صعوبة الأرقام",
            "verdict": f"{len(items)} سؤال تحدي بعمق {depth}"}


def term_etymology(term: str, origin: str = "", source: str = "") -> dict:
    """١٤٨: أصل تسمية المصطلح — من غير مصدر موثّق تفضل «مش معروف»، مش تخمين."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    o, s = _w(origin), _w(source)
    if not o or not s:
        return {"ok": True, "term": t, "known": False,
                "verdict": "أصل التسمية مش موثّق عندي — مش هخترع سبب"}
    return {"ok": True, "term": t, "known": True, "origin": o, "source": s,
            "verdict": f"أصل التسمية: {o} (المصدر: {s})"}


def idea_dialogue(idea: str, turns) -> dict:
    """١٤٤: تحويل فكرة إلى حوار تعليمي قصير، كل رد جملتين على الأكثر."""
    i = _w(idea)
    ts = _list(turns)
    if not i:
        return {"ok": False, "verdict": "محتاج الفكرة"}
    if not ts:
        return {"ok": False, "verdict": "محتاج جولات الحوار"}
    long_turns = [n + 1 for n, t in enumerate(ts) if len(t.split()) > 30]
    if long_turns:
        return {"ok": False, "too_long": long_turns,
                "verdict": "جولات طويلة — الحوار التعليمي قصير"}
    return {"ok": True, "idea": i, "turns": ts,
            "verdict": f"حوار من {len(ts)} جولة على فكرة واحدة"}


def note_methods_compare(methods, content_type: str = "") -> dict:
    """١٤٦: مقارنة طرق التدوين (نقاط/خريطة ذهنية) حسب نوع المحتوى."""
    ms = _list(methods)
    if not ms:
        return {"ok": False, "verdict": "محتاج طرق التدوين اللي بتقارنها"}
    c = _w(content_type)
    table = {"نقاط": "تفاصيل وقوائم وأحكام متتابعة", "خريطة ذهنية": "علاقات وفروع وترابط",
             "جدول": "مقارنات وأوجه فرق", "تلخيص سردي": "قصة أو نص متصل"}
    rows = [{"method": m, "best_for": table.get(m, "غير محدد")} for m in ms]
    return {"ok": True, "content": c, "rows": rows,
            "rule": "الاختيار حسب شكل المحتوى مش حسب العادة",
            "verdict": "اختر الطريقة اللي تناسب شكل المحتوى"}


def varied_activities(lesson: str, used_modes) -> dict:
    """١٣٠: تنويع أنشطة المراجعة لنفس الدرس بدل تكرار نفس الأسلوب."""
    l = _w(lesson)
    used = _list(used_modes)
    if not l:
        return {"ok": False, "verdict": "محتاج الدرس"}
    fresh = [m for m in MODES if m not in used]
    if not fresh:
        return {"ok": True, "lesson": l, "next": MODES[0], "exhausted": True,
                "verdict": "كل الأنماط استُخدمت — نرجع لأولها بترتيب مختلف"}
    return {"ok": True, "lesson": l, "next": fresh[0], "available": fresh,
            "verdict": f"نمط جديد للدرس: {fresh[0]}"}


def speed_quiz(questions, seconds_per_question: int, answers=None) -> dict:
    """١٣٨: اختبار سرعة الإجابة المباشرة — الوقت مقياس سرعة مش سبب خصم في المعلومة."""
    qs = _list(questions)
    if not qs:
        return {"ok": False, "verdict": "محتاج أسئلة مباشرة"}
    if seconds_per_question < 1:
        return {"ok": False, "verdict": "زمن السؤال لازم ثانية على الأقل"}
    budget = seconds_per_question * len(qs)
    out = {"ok": True, "questions": len(qs), "seconds_each": seconds_per_question,
           "budget_seconds": budget,
           "rule": "الغلط بيتحسب معلومة، والبطء بيتحسب سرعة — منفصلين"}
    if answers is not None:
        given = _list(answers)
        if len(given) != len(qs):
            return {"ok": False, "verdict": "عدد الإجابات لازم يساوي عدد الأسئلة"}
        out["answered"] = len(given)
    return out


def session_close(done, next_step: str = "", minutes: int = 0) -> dict:
    """١٥٠: ختام سريع للجلسة — اللي خلص، والخطوة الجاية، من غير قطع مفاجئ."""
    d = _list(done)
    if not d:
        return {"ok": False, "verdict": "محتاج اللي خلص في الجلسة"}
    nxt = _w(next_step)
    return {"ok": True, "done": d, "next": nxt or "تحديد الخطوة الجاية في الجلسة اللي بعدها",
            "minutes": int(minutes),
            "verdict": f"الجلسة خلصت بـ{len(d)} إنجاز" + (f"، وبعدها: {nxt}" if nxt else "")}


def failure_analysis(steps, divergence: int = 0) -> dict:
    """١٢٨: تحليل فشل الحل — أول خطوة انحرفت، والباقي مش بيتحسب تاني."""
    st = _list(steps)
    if not st:
        return {"ok": False, "verdict": "محتاج خطوات الحل"}
    d = int(divergence)
    if not 1 <= d <= len(st):
        return {"ok": False, "verdict": f"رقم الخطوة لازم بين ١ و{len(st)}"}
    return {"ok": True, "divergence": d, "first_wrong": st[d - 1],
            "after": st[d:],
            "rule": "الخصم على أول انحراف، والخطوات المترتبة مش بتتخصم مرتين",
            "verdict": f"أول انحراف في الخطوة {d}: {st[d - 1]}"}


def reply_templates(templates, key: str = "") -> dict:
    """١٣١: حفظ قوالب ردود متكررة واسترجاعها بالمفتاح بدل إعادة الكتابة."""
    if isinstance(templates, dict):
        store = {_w(k): _w(v) for k, v in templates.items() if _w(k) and _w(v)}
    else:
        store = {}
        for t in templates or []:
            if isinstance(t, dict) and _w(t.get("key")) and _w(t.get("text")):
                store[_w(t["key"])] = _w(t["text"])
    if not store:
        return {"ok": False, "verdict": "محتاج القوالب بمفاتيحها"}
    k = _w(key)
    if not k:
        return {"ok": True, "keys": list(store), "verdict": f"{len(store)} قالب محفوظ"}
    if k not in store:
        return {"ok": False, "keys": list(store), "verdict": f"مفيش قالب باسم {k}"}
    return {"ok": True, "key": k, "text": store[k], "verdict": store[k]}


def compare_phrasings(first: str, second: str, goal: str = "شرح") -> dict:
    """١٣٤: مقارنة صياغتين لنفس الفكرة — مباشر مقابل تفصيلي، حسب الهدف."""
    a, b, g = _w(first), _w(second), _w(goal)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الصياغتين"}
    wa, wb = len(a.split()), len(b.split())
    pick = a if (g == "إجابة سريعة" or wa < wb) else b
    if g == "شرح" and wb > wa:
        pick = b
    return {"ok": True, "words": {"first": wa, "second": wb}, "goal": g,
            "pick": pick,
            "rule": "المباشر للإجابة السريعة، والتفصيلي للشرح",
            "verdict": "اختار " + ("الصياغة الأولى" if pick == a else "الصياغة التانية")}


def resume_after_break(subject: str, last_topic: str = "", days: int = 0) -> dict:
    """١٣٥: العودة لمادة بعد انقطاع — نبدأ من آخر موضوع مش من أول الكتاب."""
    s = _w(subject)
    if not s:
        return {"ok": False, "verdict": "محتاج المادة"}
    d = int(days)
    last = _w(last_topic)
    if d < 0:
        return {"ok": False, "verdict": "عدد أيام الانقطاع غير صالح"}
    if not last:
        return {"ok": True, "subject": s, "start": "أول موضوع اتذاكر قبل الانقطاع",
                "verdict": "محتاج آخر موضوع وقفت عنده عشان نبدأ منه"}
    warm = "مراجعة سريعة" if d >= 7 else "متابعة مباشرة"
    return {"ok": True, "subject": s, "start": last, "mode": warm, "days": d,
            "verdict": f"نبدأ من «{last}» بـ{warm} بعد {d} يوم"}


def source_list(sources) -> dict:
    """١٣٧: تنظيم قائمة مصادر — كل مصدر بعنوانه ورابطه، وبلا تكرار."""
    out, seen = [], set()
    for s in sources or []:
        if isinstance(s, dict):
            title = _w(s.get("title"))
            url = _w(s.get("url"))
            date = _w(s.get("date"))
        else:
            title, url, date = _w(s), "", ""
        if not title and not url:
            continue
        key = (title.lower(), url.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title, "url": url, "date": date})
    if not out:
        return {"ok": False, "verdict": "محتاج المصادر اللي رجعت ليها"}
    missing_url = [o["title"] or "مصدر" for o in out if not o["url"]]
    return {"ok": True, "sources": out, "missing_url": missing_url,
            "verdict": (f"{len(out)} مصدر منظم" +
                        (f"، {len(missing_url)} بلا رابط" if missing_url else ""))}


def holiday_plan(hours: int, must_rest: bool = True) -> dict:
    """١٤٠: جدول مراجعة مصغر ليوم إجازة — راحة محسوبة بلا إحساس بالذنب."""
    h = int(hours)
    if not 1 <= h <= 12:
        return {"ok": False, "verdict": "ساعات يوم الإجازة لازم بين ١ و١٢"}
    blocks = []
    left = h
    while left > 0:
        n = min(2, left)
        blocks.append(n)
        left -= n
    plan = [{"block": i + 1, "hours": b, "then": "راحة ١٥ دقيقة"} for i, b in enumerate(blocks)]
    rest = "راحة كاملة بعد كل كتلتين" if must_rest else "راحة قصيرة"
    return {"ok": True, "hours": h, "blocks": plan, "rest": rest,
            "rule": "الإجازة جزء من الخطة مش تقصير فيها",
            "verdict": f"{h} ساعة في {len(blocks)} كتلة، و{rest}"}


def notes_cleanup(notes, older_than_days: int = 30, today: str = "") -> dict:
    """١٤٣: تصفية الملاحظات القديمة — اقتراح أرشفة، مش حذف صامت."""
    items = []
    for n in notes or []:
        if isinstance(n, dict):
            title = _w(n.get("title") or n.get("text"))
            age = n.get("age_days")
        else:
            title, age = _w(n), None
        if not title:
            continue
        try:
            age = int(age) if age is not None else 0
        except (TypeError, ValueError):
            age = 0
        items.append({"title": title, "age_days": age})
    if not items:
        return {"ok": False, "verdict": "محتاج الملاحظات"}
    keep = [i["title"] for i in items if i["age_days"] < int(older_than_days)]
    archive = [i["title"] for i in items if i["age_days"] >= int(older_than_days)]
    return {"ok": True, "keep": keep, "archive": archive,
            "rule": "الأرشفة باقتراح وموافقة — مفيش حذف من غير إذن",
            "verdict": f"{len(archive)} ملاحظة مرشحة للأرشفة، و{len(keep)} تفضل"}


def monthly_goal_review(goal: str, progress, days_left: int = 0) -> dict:
    """١٤٧: مراجعة الهدف الشهري — الفارق عن الهدف وخطوة واحدة للأسبوع الجاي."""
    g = _w(goal)
    if not g:
        return {"ok": False, "verdict": "محتاج هدف الشهر"}
    p = _list(progress)
    d = int(days_left)
    if d < 0:
        return {"ok": False, "verdict": "عدد الأيام المتبقية غير صالح"}
    step = ("خطوة واحدة صغيرة" if d <= 7 else "خطوتين")
    return {"ok": True, "goal": g, "done": p, "days_left": d, "next_step": step,
            "verdict": f"الهدف: {g} — خلص {len(p)}، وباقي {d} يوم"}
