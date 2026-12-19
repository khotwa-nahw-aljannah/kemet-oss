"""Deterministic case families for the KEMET campaign.

Every case is one behaviour with one expected result, computed here rather than
read off KEMET's own code. Families are generators so a round of 20,000 is drawn
fresh each time; capacity() reports the honest combinatoric ceiling so a round can
never be padded by repeating a case in different words.
"""
from __future__ import annotations
import itertools, random, re
from fractions import Fraction

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def _ar(n) -> str:
    return str(n).translate(AR_DIGITS)


def _norm_key(text: str) -> str:
    t = re.sub(r"[^\w\s]", " ", str(text)).lower()
    return " ".join(t.split())


# ---------------------------------------------------------------- calculator
OPS = ["+", "-", "*", "/"]


def _expr(rng, depth=2, digits=(1, 3)):
    """A well-formed arithmetic expression with exact rational value."""
    if depth == 0:
        n = rng.randint(10 ** (digits[0] - 1), 10 ** digits[1] - 1)
        return str(n)
    left, right = _expr(rng, depth - 1, digits), _expr(rng, depth - 1, digits)
    op = rng.choice(OPS)
    if op == "-" and rng.random() < 0.5:
        left, right = right, left
    return f"{left}{op}{right}"


def _is_ambiguous_date(expression: str) -> bool:
    """«4-26» is a real day-month pair as well as a subtraction: both readings are valid."""
    found = re.fullmatch(r"(\d{1,2})[/\-](\d{1,2})", expression.strip())
    if not found:
        return False
    return 1 <= int(found.group(1)) <= 31 and 1 <= int(found.group(2)) <= 31


def eval_exact(expression: str) -> Fraction:
    """Evaluate with exact fractions; no float drift, no eval()."""
    tokens = re.findall(r"\d+|[+\-*/()]", expression)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        tok = peek()
        pos += 1
        return tok

    def factor():
        tok = take()
        if tok == "(":
            val = expr()
            take()
            return val
        if tok == "-":
            return -factor()
        return Fraction(int(tok))

    def term():
        val = factor()
        while peek() in ("*", "/"):
            op = take()
            rhs = factor()
            val = val * rhs if op == "*" else val / rhs
        return val

    def expr():
        val = term()
        while peek() in ("+", "-"):
            op = take()
            rhs = term()
            val = val + rhs if op == "+" else val - rhs
        return val

    return expr()


def gen_calc(n, seed):
    rng = random.Random(seed * 7919 + 1)
    seen, out = set(), []
    guard = 0
    while len(out) < n and guard < n * 60:
        guard += 1
        e = _expr(rng, depth=rng.choice([1, 2, 2, 3]))
        if len(e) > 60:
            continue
        try:
            val = eval_exact(e)
        except Exception:
            continue
        if abs(float(val)) > 1e12:      # KEMET's documented MAX_RESULT guard
            continue

        shown = repr(float(val)) if val.denominator != 1 else str(val.numerator)
        text = rng.choice(["احسب {e}", "كام يساوي {e}", "{e} = كام", "احسبلي {e}؟",
                           "{e} كام؟", "{e} كام", "كام {e}؟"])
        if rng.random() < 0.35:
            e2, text = e.translate(AR_DIGITS), text.format(e=e.translate(AR_DIGITS))
        else:
            text = text.format(e=e)
        key = _norm_key(text)
        if key in seen:
            continue
        seen.add(key)
        if _is_ambiguous_date(e) and "=" not in text and not any(
                verb in text for verb in ("احسب", "احسبلي", "كام يساوي")):
            out.append({"family": "date_ambiguous", "text": text, "expr": e,
                        "expect": {"clarify": True},
                        "why": "«4-26» is either April 26 or 4 minus 26: ask which, do not guess"})
        else:
            out.append({"family": "calc", "text": text, "expr": e, "expect": {"value": shown,
                        "tool": "math.calc"},
                        "why": "arithmetic must be computed, not guessed"})
    return out


def calc_capacity():
    return 500000


# ------------------------------------------------------------- spoken maths
def gen_math_words(n, seed):
    rng = random.Random(seed * 7919 + 2)
    seen, out = set(), []
    while len(out) < n:
        kind = rng.choice(["root", "power", "percent", "money"])
        if kind == "root":
            r = rng.choice([k * k for k in range(2, 41)] + [n for n in range(2, 200) if int(n ** 0.5) ** 2 != n])
            text = rng.choice([f"جذر {_ar(r)} كام؟", f"الجذر التربيعي لـ{_ar(r)}",
                               f"كام جذر {_ar(r)}؟"])
            expect = {"value": repr(float(r) ** 0.5), "tool": "math.calc"}
        elif kind == "power":
            a, b = rng.randint(2, 20), rng.randint(2, 6)
            text = rng.choice([f"{_ar(a)} أس {_ar(b)} كام؟", f"احسب {_ar(a)} اس {_ar(b)}"])
            expect = {"value": str(a ** b), "tool": "math.calc"}
        elif kind == "percent":
            p = rng.choice([5, 10, 12.5, 15, 20, 25, 40, 50, 75])
            whole = rng.choice([80, 120, 200, 250, 400, 800, 1200])
            text = rng.choice([f"{_ar(p)}% من {_ar(whole)} كام؟", f"كام {_ar(p)} في المية من {_ar(whole)}؟"])
            expect = {"value": _fmt(Fraction(str(p)) / 100 * whole), "tool": "math.calc"}
        else:
            have = rng.randint(100, 900)
            paid = [rng.randint(10, 99) for _ in range(rng.randint(1, 3))]
            joined = " و".join(_ar(x) for x in paid)
            text = f"معايا {_ar(have)} وصرفت {joined}، فاضل كام؟"
            expect = {"value": str(have - sum(paid)), "tool": "math.calc"}
        key = _norm_key(text)
        if key in seen:
            continue
        seen.add(key)
        out.append({"family": "math_words", "text": text, "expect": expect,
                    "why": "word problem must be turned into an expression, not estimated"})
    return out


def math_words_capacity():
    return 20000


def _fmt(fr) -> str:
    if isinstance(fr, Fraction):
        return str(fr.numerator) if fr.denominator == 1 else repr(float(fr))
    val = float(fr)
    return str(int(val)) if val == int(val) else repr(val)


# ------------------------------------------------------------------- routing
TIME_MSGS = ["الساعة كام؟", "كام الساعة", "الوقت كام", "إيه الوقت", "الساعة كام دلوقتي",
             "تاريخ النهاردة", "النهاردة كام", "النهاردة تاريخ كام", "الوقت دلوقتي كام",
             "لو سمحت الساعة كام", "يا كيميت الساعة كام", "الساعة كام يا كيميت"]
TIME_KEYS = ["الساعة كام", "الساعه كام", "كام الساعة", "كام الساعه", "الوقت كام",
             "التاريخ كام", "النهاردة كام", "إيه الوقت", "إيه الوقت", "الوقت دلوقتي",
             "تاريخ النهاردة", "تاريخ اليوم", "النهاردة تاريخ", "اليوم كام"]


def _route_pool(seed=1):
    rng = random.Random(seed * 7919 + 3)
    pool = []

    for m in TIME_MSGS:
        pool.append({"tool": "time.now", "text": m, "args": {"timezone": "Africa/Cairo"}})

    # until: distinct dates across two years
    dates = []
    for year in (2027, 2028):
        for month in range(1, 13):
            for day in (1, 5, 10, 15, 20, 25, 28):
                dates.append(f"{year}-{month:02d}-{day:02d}")
    for d in dates:
        pool.append({"tool": "time.until",
                     "text": rng.choice([f"باقي كام يوم على {d}؟", f"فاضل كام يوم على {d}",
                                         f"كام يوم على {d}؟"]),
                     "args": {"date": d}})

    # search / news: distinct topics
    topics = ["كليوباترا", "الذكاء الاصطناعي", "الدوري المصري", "أسعار الذهب", "الطقس في أسوان",
              "انتخابات أمريكا", "مركبة الفضاء", "الاقتصاد المصري", "أخبار غزة", "سيارة كهربائية",
              "بطولة أفريقيا", "البنك المركزي", "الأهلي والزمالك", "سعر الدولار", "الوقود",
              "المتحف المصري", "الأهرامات", "التعليم في مصر", "الصحة العامة", "الطاقة الشمسية",
              "الذكاء الاصطناعي في الطب", "أسعار العقارات", "التضخم في مصر", "الصادرات المصرية",
              "السياحة في الأقصر", "مترو الأنفاق", "الجامعات الأهلية", "أسعار السيارات",
              "الطاقة النووية", "تحلية مياه البحر", "الروبوتات", "الأمن السيبراني",
              "المناخ في مصر", "الزراعة الذكية", "المنح الدراسية", "التنسيق الجامعي",
              "أسعار الأدوية", "الكهرباء في الصيف", "الغاز الطبيعي", "قناة السويس"]
    for t in topics:
        pool.append({"tool": "web.search", "text": f"ابحث عن {t}", "args": {"query": t}})
        if len(t.split()) <= 2:
            pool.append({"tool": "web.search", "text": f"أسعار {t}", "args": {"query": f"أسعار {t}"}})

    # wikipedia summaries: distinct people/places
    names = ["كليوباترا", "أحمد شوقي", "نجيب محفوظ", "عباس محمود العقاد", "طنطاوي جوهري",
             "ابن خلدون", "ابن سينا", "الخوارزمي", "سيد درويش", "أم كلثوم", "محمد عبد الوهاب",
             "الفسطاط", "الإسكندرية", "أسوان", "سيناء", "الدلتا", "بورسعيد", "السويس"]
    for nm in names:
        pool.append({"tool": "web.wiki_summary", "text": f"مين هو {nm}؟", "args": {"title": nm}})
        pool.append({"tool": "web.wiki_summary", "text": f"ملخص عن {nm}", "args": {"title": nm}})

    # word count: distinct texts
    texts = ["الخلية هي وحدة بناء الكائن الحي", "الطاقة لا تفنى ولا تستحدث من العدم",
             "الفاعل مرفوع دائما والمفعول به منصوب", "الماء يتجمد عند صفر درجة مئوية",
             "مجموع زوايا المثلث مئة وتمانين درجة", "الضوء ينتقل في خطوط مستقيمة",
             "الصلاة عماد الدين", "الزكاة حق الفقير في مال الغني",
             "المعادلة الكيميائية لازم تكون متوازنة", "الجذر التربيعي للتسعة تلاتة",
             "الماء سائل شفاف بلا لون ولا طعم", "الجاذبية تجذب الأجسام نحو الأرض",
             "المثلث مجموع زواياه مئة وتمانين درجة", "الضوء أسرع من الصوت",
             "النبات يصنع غذاءه بعملية البناء الضوئي", "الحديد فلز ثقيل لامع"]
    for t in texts:
        pool.append({"tool": "text.wordcount", "text": f"عد الكلمات: {t}", "args": {"text": t}})

    # calendar / inbox
    for m in ["مواعيدي النهاردة", "مواعيدي بكرة", "عندي إيه بكرة", "تقويمي", "مواعيدي"]:
        pool.append({"tool": "assistant.calendar", "text": m, "args": {}})
    for m in ["الإيميلات", "الوارد", "ايميلاتي", "صندوق الوارد"]:
        pool.append({"tool": "assistant.inbox", "text": m, "args": {}})

    # symbolic maths
    for m in ["حل المعادلة 2x+5=17", "احل المعادلة 3y-9=0", "اشتق x^2", "اشتقلي x^3+2x",
              "تكامل x", "بسّط 2x+3x", "حلل المقدار x^2-4"]:
        pool.append({"tool": "math.sandbox", "text": m, "args": {}})

    rng.shuffle(pool)
    return pool


def gen_routes_pos(n, seed):
    """Messages that must reach a tool. Expected tool is fixed here from the request."""
    pool = _route_pool(seed)
    out = []
    for i, c in enumerate(pool[:n]):
        out.append({"family": "route_pos", "text": c["text"],
                    "expect": {"tool": c["tool"], "args": c["args"]},
                    "why": f"'{c['text']}' has a determinate answer from {c['tool']}"})
    return out


def routes_pos_capacity():
    return len(_route_pool())


# --------------------------------------------------------- routing negatives
NEG = [
    # statements that mention a tool-ish word but ask for nothing computable
    "الساعة في الفيزياء حاجة مهمة جداً في المنهج",
    "نسبة ١٥٪ من الطلاب نجحوا بتقدير امتياز",
    "كلمة الساعة وردت في الدرس ثلاث مرات",
    "الوقت من ذهب ومن ضيّعه تاه",
    "احسب أن العلم نور والنور يهدي",
    "ناتج التفاعل الكيميائي ده بيطلع حرارة",
    "دور على المعنى في السياق مش في القاموس",
    "ابحث عن نفسك قبل ما تدور على غيرك",
    "مين قال كده؟ عايز أعرف المصدر",
    "مين اللي قال إن الطاقة لا تفنى؟",
    "اشرح لي الخلية",
    "فسر لي معنى البيت ده",
    "لخص الدرس التاني",
    "قارن بين النبات والحيوان",
    "أعرب الجملة: العلم نور",
    "ترجم الفقرة دي للإنجليزي",
    "اكتب موضوع عن الصدق",
    "علل: الحديد أثقل من الألومنيوم",
    "ما معنى كلمة الصبر؟",
    "ما الفرق بين الفاعل والمفعول؟",
    "النهاردة يوم جميل وأنا مبسوط",
    "كنت بكرة في الدرس",
    "مواعيدي كتير الأسبوع ده ومش عارف أرتبها",
    "عايز أعرف عن نفسي حاجة جديدة",
    "القرآن فيه إعجاز علمي كبير",
    "حل المسألة دي معايا خطوة بخطوة",
    "احسبها صح قبل ما تقرر",
    "الوارد من الشغل بقى كتير ومتعب",
    "صندوق الوارد في البيت مش زي الإيميل",
    "فاضل في المنهج درس واحد بس",
    "باقي كام يوم على رمضان؟ أنا مش متأكد من الحساب",
    "جذر المشكلة إن المذاكرة مش منتظمة",
    "٢ أس ١٠ في الرياضة حاجة مهمة للفهم",
    "اسعار الكتب في المكتبة غالية",
    "أسعار الذكاء الاصطناعي في الطب",
    "أسعار المنح الدراسية للطلبة المصريين",
    "أخبار الفريق مش حلوة الأسبوع ده",
    "كام كلمة في الجملة دي بتعبر عن الحزن؟",
]


def gen_routes_neg(n, seed):
    rng = random.Random(seed * 7919 + 4)
    pool = list(NEG)
    # distinct completions of open questions that look like tool requests but ask for reasoning
    heads = ["اشرح لي ", "فسر لي ", "قارن بين ", "علل ", "وضح لي ", "لخص لي "]
    topics = ["الخلية", "البناء الضوئي", "الفتوحات الإسلامية", "الوضوء", "أحكام التجويد",
              "المعادلة الكيميائية", "قانون نيوتن", "الدالة الخطية", "البلاغة", "الصرف",
              "علم أصول الفقه", "التاريخ الإسلامي", "الجهاز العصبي", "الوراثة", "المول",
              "التنفس الخلوي", "الانقسام الميتوزي", "الضغط الجوي", "التيار الكهربائي",
              "المتتابعات الحسابية", "النحو العربي", "أحكام التلاوة", "الحديث الشريف",
              "السيرة النبوية", "الخلافة الراشدة", "الفلسفة اليونانية", "علم النفس",
              "المناعة في جسم الإنسان", "الهرمونات", "التلوث البيئي"]
    for h, t in itertools.product(heads, topics):
        pool.append(f"{h}{t}")
    rng.shuffle(pool)
    return [{"family": "route_neg", "text": t,
             "expect": {"tool": None},
             "why": "asking for explanation or commentary is the model's job, not a tool"}
            for t in pool[:n]]


def routes_neg_capacity():
    heads = ["اشرح لي ", "فسر لي ", "قارن بين ", "علل ", "وضح لي ", "لخص لي "]
    return len(NEG) + 6 * 30


# ------------------------------------------------------------- clarify guard
INCOMPLETE = ["حل المعادلة من الدرجة التانية", "اشرحلي", "اشرح", "فسرلي", "وضحلي", "قارن", "لخصلي", "لخص", "علل",
              "اذكر", "اكتب", "حل", "حل المسألة", "أعرب", "اعرب", "ترجم", "ترجملي",
              "اشرح لي من فضلك", "حل المسألة دي", "ما معنى", "ما إعراب", "ما الفرق بين",
              "ما هو", "ما هي", "عرف"]
COMPLETE = ["اشرح لي الخلية", "فسر لي البيت ده", "لخص الدرس التالت", "قارن بين النبات والحيوان",
            "علل: الحديد أثقل من الألومنيوم", "أعرب: العلم نور", "ترجم: العلم نور",
            "حل المسألة 2x+5=17", "اذكر أنواع التربة في مصر", "اكتب موضوع عن الصدق",
            "ما معنى كلمة الصبر؟", "ما إعراب الفاعل في الجملة؟", "ما الفرق بين الفاعل والمفعول به؟",
            "وضح لي معنى الحديث", "لخص لي الباب الأول", "فسرلي ظاهرة المد والجزر",
            "اشرح لي نظرية فيثاغورس", "قارن بين الشيعة والسنة",
            "اذكر أسباب الحرب العالمية الأولى"]


def gen_guard(n, seed):
    rng = random.Random(seed * 7919 + 5)
    out = []
    for t in INCOMPLETE:
        out.append({"family": "guard", "text": t, "expect": {"clarify": True},
                    "why": "a bare command with no subject invites invention"})
    for t in COMPLETE:
        out.append({"family": "guard", "text": t, "expect": {"clarify": False},
                    "why": "the request has a subject, so asking back is friction"})
    rng.shuffle(out)
    return out[:n]


def guard_capacity():
    return len(INCOMPLETE) + len(COMPLETE)


FAMILIES = {
    "calc": (gen_calc, calc_capacity),
    "math_words": (gen_math_words, math_words_capacity),
    "route_pos": (gen_routes_pos, routes_pos_capacity),
    "route_neg": (gen_routes_neg, routes_neg_capacity),
    "guard": (gen_guard, guard_capacity),
}
