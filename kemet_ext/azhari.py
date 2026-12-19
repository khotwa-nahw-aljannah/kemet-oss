"""المنهج الأزهري: نطاق السؤال، المتون، الإعراب، الصرف، المصطلحات، والفقه.

كل حاجة هنا محلية ومن غير شبكة، والأهم إنها **مش بتدّعي**: اللي مش متحقق
من مصدر بيقول «مش متحقق»، واللي خارج المقرر بيقول «خارج المقرر».
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# --------------------------------------------------------------- ١) النطاق
CURRICULUM: dict[str, tuple[str, ...]] = {
    "النحو": ("مبتدأ", "خبر", "فاعل", "مفعول", "إعراب", "جملة اسمية", "جملة فعلية",
              "كان", "إن", "حال", "تمييز", "مفعول به", "نائب فاعل"),
    "الصرف": ("وزن", "ميزان", "إعلال", "إبدال", "أصل", "مجرد", "مزيد", "مصدر", "اشتقاق"),
    "البلاغة": ("تشبيه", "استعارة", "كناية", "مجاز", "بيان", "بديع", "معاني", "صورة"),
    "الفقه": ("صلاة", "طهارة", "وضوء", "زكاة", "صوم", "حج", "بيع", "نكاح", "حدود"),
    "الحديث": ("حديث", "سند", "متن", "رواية", "درجة"),
    "التفسير": ("آية", "تفسير", "سبب النزول", "قرآن"),
    "التوحيد": ("عقيدة", "توحيد", "أسماء", "صفات", "إيمان"),
}

GRADES = ("الأول الثانوي", "الثاني الثانوي", "الثالث الثانوي")


@dataclass(frozen=True)
class ScopeMatch:
    subject: str
    chapter: str
    in_scope: bool
    confidence: float
    note: str = ""

    def line(self) -> str:
        if self.in_scope:
            return f"السؤال في نطاق {self.subject} — باب {self.chapter}."
        return f"السؤال خارج المقرر ({self.subject or 'مش واضح'}). {self.note}".strip()


def match_scope(question: str, *, grade: str = "الثالث الثانوي") -> ScopeMatch:
    body = question or ""
    scores = {subject: sum(1 for word in words if word in body)
              for subject, words in CURRICULUM.items()}
    subject = max(scores, key=lambda name: scores[name])
    hits = scores[subject]
    if hits == 0:
        return ScopeMatch("", "", False, 0.0,
                          "مفيش كلمة من المنهج في السؤال — محتاج يتأكد قبل الإجابة.")
    chapter = next(word for word in CURRICULUM[subject] if word in body)
    return ScopeMatch(subject, chapter, True, round(min(0.95, 0.4 + 0.2 * hits), 2),
                      f"الصف: {grade}")


# --------------------------------------------------------------- ٢) المتون
@dataclass(frozen=True)
class Matn:
    title: str
    text: str
    note: str = "نص تجريبي للاختبار، مش نسخة معتمدة"

    def find_passage(self, query: str, *, width: int = 160) -> str:
        words = [w for w in (query or "").split() if len(w) > 1]
        if not words:
            return ""
        best, best_score = "", 0
        for sentence in re.split(r"[.،؛\n]", self.text):
            score = sum(1 for word in words if word in sentence)
            if score > best_score:
                best, best_score = sentence.strip(), score
        return best[:width]


MATNS: tuple[Matn, ...] = (
    Matn("الآجرومية (مقتطف)",
         "الكلام هو اللفظ المركب المفيد بالوضع. وأقسامه ثلاثة: اسم وفعل وحرف. "
         "فالاسم يعرف بالخفض والتنوين والنداء والالف واللام وحروف الخفض."),
    Matn("متن العوامل (مقتطف)",
         "العوامل في النحو على ثلاثة أقسام: عامل يدخل على الاسم فيرفعه، "
         "وعامل يدخل عليه فينصبه، وعامل يدخل عليه فيخفضه."),
)


def find_in_matn(query: str, title: str | None = None) -> dict:
    candidates = [m for m in MATNS if title is None or title in m.title] or list(MATNS)
    best = max(candidates, key=lambda m: len(m.find_passage(query)))
    passage = best.find_passage(query)
    if not passage:
        return {"found": False, "title": "", "passage": "", "note": "مش لاقي في المتون المحفوظة"}
    return {"found": True, "title": best.title, "passage": passage, "note": best.note}


# --------------------------------------------------------------- ٣) الإعراب
NAWASIKH_HURUF = ("إن", "أن", "كأن", "لكن", "ليت", "لعل")
NAWASIKH_AFAL = ("كان", "أصبح", "أمسى", "ظل", "بات", "صار", "ليس")


@dataclass(frozen=True)
class WordRole:
    word: str
    role: str
    case: str
    marker: str
    confidence: float = 0.6


def irab(sentence: str) -> list[WordRole]:
    """تقطيع أوّلي بأدوار ظاهرة، بثقة مكتوبة — مش إعراب نهائي."""
    words = [w for w in re.split(r"\s+", (sentence or "").strip()) if w]
    out: list[WordRole] = []
    for index, word in enumerate(words):
        bare = word.strip(".,،؟!:؛")
        if bare in NAWASIKH_HURUF:
            out.append(WordRole(bare, "حرف ناسخ", "-", "-", 0.9))
            continue
        if bare in NAWASIKH_AFAL:
            out.append(WordRole(bare, "فعل ناسخ", "-", "-", 0.9))
            continue
        previous = words[index - 1].strip(".,،؟!:؛") if index else ""
        if previous in NAWASIKH_HURUF:
            out.append(WordRole(bare, "اسم الناسخ", "منصوب", "الفتحة", 0.8))
            continue
        if previous in NAWASIKH_AFAL:
            out.append(WordRole(bare, "اسم الناسخ", "مرفوع", "الضمة", 0.75))
            continue
        if bare.startswith("ب") and len(bare) > 3:
            out.append(WordRole(bare, "اسم مجرور", "مجرور", "الكسرة", 0.55))
            continue
        if bare.endswith("ون") or bare.endswith("ين"):
            out.append(WordRole(bare, "جمع", "مرفوع" if bare.endswith("ون") else "منصوب",
                                "الواو" if bare.endswith("ون") else "الياء", 0.6))
            continue
        out.append(WordRole(bare, "اسم", "مرفوع", "الضمة", 0.5))
    if len(out) >= 2 and out[0].role == "اسم" and out[1].role == "اسم":
        out[0] = WordRole(out[0].word, "مبتدأ", out[0].case, out[0].marker, 0.7)
        out[1] = WordRole(out[1].word, "خبر", out[1].case, out[1].marker, 0.7)
    return out


def irab_lines(sentence: str) -> list[str]:
    return [f"{r.word}: {r.role} — {r.case} ({r.marker})" for r in irab(sentence)]


# --------------------------------------------------------------- ٤) الصرف
PATTERNS = {
    "فاعل": ("فاعل",),
    "مفعول": ("مفعول",),
    "مفعال": ("مفعال",),
    "استفعال": ("استفعال",),
    "تفاعل": ("تفاعل",),
    "انفعال": ("انفعال",),
    "مفعل": ("مفعل",),
}
WEAK_LETTERS = "اوي"


def strip_affixes(word: str) -> str:
    body = (word or "").strip(".,،؟!")
    for prefix in ("وال", "بال", "كال", "فال", "ال", "است", "مست", "ان", "افت", "ت", "ي", "ن", "م"):
        if body.startswith(prefix) and len(body) - len(prefix) >= 3:
            body = body[len(prefix):]
            break
    for suffix in ("ات", "ون", "ين", "ان", "ها", "هم", "كم", "ة", "ه"):
        if body.endswith(suffix) and len(body) - len(suffix) >= 3:
            body = body[:-len(suffix)]
            break
    return body


def wazn(word: str) -> dict:
    """وزن تقديري + أصل ثلاثي/رباعي + ملاحظات إعلال. تقديري مش قطعي."""
    body = strip_affixes(word)
    root = [ch for ch in body if ch not in "اأإآىوي"]
    notes = []
    if any(ch in WEAK_LETTERS for ch in body[1:]):
        notes.append("فيها حرف علة — يُراجع الإعلال")
    if len(root) == 3:
        shape = "ثلاثي"
    elif len(root) == 4:
        shape = "رباعي"
    else:
        shape = "مش واضح"
    return {"word": word, "stem": body, "root_letters": "".join(root),
            "shape": shape, "notes": notes}


# --------------------------------------------------------------- ٥) المصطلحات
TERMS = {
    "المبتدأ": "اسم مرفوع في أول الجملة الاسمية، والخبر يُخبر به عنه.",
    "الخبر": "الجزء اللي بيكمّل معنى المبتدأ في الجملة الاسمية.",
    "الفاعل": "اسم مرفوع فعل الفعل، وبيتقدّم عليه الفعل.",
    "المفعول به": "اسم منصوب وقع عليه فعل الفاعل.",
    "الحال": "منصوب بيبيّن هيئة صاحبها وقت الفعل.",
    "التمييز": "اسم منصوب بيرفع الإبهام عن مقدار أو جنس.",
    "البدل": "تابع بيحل محل متبوعه في الحكم.",
    "العطف": "تبعية بين كلمتين بحرف عطف.",
    "الإعلال": "تغيّر حرف العلة بقلب أو تسكين أو حذف.",
    "الإبدال": "وضع حرف مكان حرف تاني.",
    "الاستعارة": "تشبيه حُذف أحد طرفيه.",
    "الكناية": "لفظ أُطلق وأُريد لازم معناه.",
}


def define(term: str) -> str:
    cleaned = (term or "").strip("؟?:، ")
    return TERMS.get(cleaned, "")


def unknown_terms(text: str) -> list[str]:
    found = [t for t in TERMS if t in (text or "")]
    return [] if found else ["مش لاقي المصطلح في المعجم"]


# --------------------------------------------------------------- ٦) الفقه
FIQH_CHAPTERS: dict[str, tuple[str, ...]] = {
    "الطهارة": ("وضوء", "غسل", "تيمم", "نجاسة", "ماء"),
    "الصلاة": ("صلاة", "ركعة", "سجود", "ركوع", "قبلة", "جماعة"),
    "الزكاة": ("زكاة", "نصاب", "حول", "مال"),
    "الصوم": ("صوم", "إفطار", "سحور", "رمضان"),
    "الحج": ("حج", "عمرة", "إحرام", "طواف"),
    "البيوع": ("بيع", "ربا", "خيار", "ثمن"),
    "النكاح": ("نكاح", "زواج", "صداق", "طلاق"),
}


def locate_masala(text: str) -> dict:
    scores = {chapter: sum(1 for word in words if word in (text or ""))
              for chapter, words in FIQH_CHAPTERS.items()}
    chapter = max(scores, key=lambda name: scores[name])
    if scores[chapter] == 0:
        return {"chapter": "", "found": False,
                "note": "مش واضح الباب — محتاج يتحدد قبل الحكم"}
    return {"chapter": chapter, "found": True, "note": "الباب الفقهي"}


MADHHAB_POSITIONS = {
    "مسح الرأس": {
        "شافعي": "فرض، والواجب مسح جزء من الرأس",
        "حنفي": "فرض، والواجب مسح ربع الرأس",
        "مالكي": "فرض لجميع الرأس",
        "حنبلي": "فرض لجميع الرأس",
    },
    "وقت العشاء": {
        "شافعي": "من مغيب الشفق الأحمر إلى ثلث الليل",
        "حنفي": "إلى نصف الليل",
        "مالكي": "إلى ثلث الليل",
        "حنبلي": "إلى نصف الليل",
    },
}


def compare_madhahib(masala: str) -> dict:
    for key, positions in MADHHAB_POSITIONS.items():
        if key in (masala or ""):
            return {"masala": key, "positions": dict(positions), "found": True}
    return {"masala": masala, "positions": {}, "found": False,
            "note": "المسألة مش في الجدول المحلي — مش هجيب حكم من دماغي"}


# --------------------------------------------------------------- ٨-٩) النقل
VERSES = {
    "قل هو الله أحد": "الإخلاص: ١",
    "إن مع العسر يسرا": "الشرح: ٦",
}
HADITHS = {
    "إنما الأعمال بالنيات": "صحيح البخاري، حديث ١",
    "الدين النصيحة": "صحيح مسلم، حديث ٥٥",
}


def verify_verse(text: str) -> dict:
    cleaned = (text or "").strip().strip("«»\"' ").replace("  ", " ")
    for verse, reference in VERSES.items():
        if cleaned == verse or cleaned in verse:
            return {"verified": True, "reference": reference, "note": "مطابق للمحفوظ"}
    return {"verified": False, "reference": "",
            "note": "مش متحقق من النص — محتاج مصحف موثوق قبل النقل"}


def verify_hadith(text: str) -> dict:
    cleaned = (text or "").strip()
    for hadith, source in HADITHS.items():
        if hadith in cleaned:
            return {"verified": True, "source": source, "grade": "منقول من مصدر",
                    "note": "المصدر مذكور، والدرجة ترجع لأهلها"}
    return {"verified": False, "source": "", "grade": "غير متحقق",
            "note": "مفيش مصدر في القاعدة — مش هقول إنه صحيح ولا ضعيف"}


# --------------------------------------------------------------- ١٠) التشكيل
HARAKAT = "ًٌٍَُِّْ"


def tashkeel_issues(text: str) -> list[str]:
    issues = []
    for word in (text or "").split():
        bare = word.strip(".,،؟!:؛")
        if not bare:
            continue
        has = any(ch in HARAKAT for ch in bare)
        if not has and len(bare) > 2:
            issues.append(f"«{bare}» من غير تشكيل")
        if bare.endswith("ا") and bare.endswith("ًا") is False and "ً" in bare:
            issues.append(f"«{bare}» تنوين قبل ألف")
    return issues


# --------------------------------------------------------------- ١١-١٢) البلاغة
FIGURES = (
    ("تشبيه", ("كأن", "مثل", "شبه", "كالـ", "كما")),
    ("استعارة", ("أسد", "بحر", "قمر", "ابتسم", "يضحك")),
    ("كناية", ("طويل النجاد", "كثير الرماد", "نؤوم الضحى")),
    ("مجاز", ("جرت", "سالت", "ضاقت")),
)


def figure_of_speech(sentence: str) -> dict:
    for name, markers in FIGURES:
        for marker in markers:
            if marker in (sentence or ""):
                return {"figure": name, "marker": marker,
                        "why": f"العلامة: {marker}", "found": True}
    return {"figure": "", "marker": "", "found": False,
            "why": "مفيش علامة واضحة — محتاج سياق أوسع"}


def extract_figures(text: str) -> list[dict]:
    out = []
    for sentence in re.split(r"[.؟!\n]", text or ""):
        if not sentence.strip():
            continue
        found = figure_of_speech(sentence)
        if found["found"]:
            out.append({"sentence": sentence.strip()[:120], **found})
    return out


def limits() -> dict[str, str]:
    return {
        "irab": "الإعراب هنا تقطيع أوّلي بثقة مكتوبة، مش حكم نهائي.",
        "hadith": "الدرجة بترجع لأهلها؛ القاعدة بتقول المصدر بس.",
        "fiqh": "مفيش فتوى: المسائل بتتنظم بأبوابها والمذاهب بتتقارن من جدول محلي.",
        "matn": "نصوص المتون هنا مقتطفات للاختبار، مش نسخ معتمدة.",
    }


def out_of_scope(question: str, *, subject: str = "النحو") -> dict:
    """كاشف خارج المقرر: السؤال في مادة تانية؟ بنقول بدل ما نوسّع."""
    match = match_scope(question)
    if not match.in_scope:
        return {"out": True, "subject": "", "note": "مفيش كلمة من المنهج في السؤال"}
    if match.subject != subject:
        return {"out": True, "subject": match.subject,
                "note": f"السؤال في {match.subject} مش {subject}"}
    return {"out": False, "subject": match.subject, "note": "داخل المقرر"}
