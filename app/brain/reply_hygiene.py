"""نظافة الرد: كلام ميت وحشو ومظهر — ستة فحوص حتمية."""
from __future__ import annotations

import re

from app.brain import book_index

META = ("كمساعد ذكاء اصطناعي", "كنموذج لغوي", "أنا نموذج", "انا نموذج",
        "كذكاء اصطناعي", "As an AI")
APOLOGY = ("آسف", "اسف", "أعتذر", "اعتذر", "معلش")
FILLER = ("بالطبع", "بالتأكيد", "سؤال رائع", "سؤال ممتاز", "يسعدني", "بكل سرور",
          "دعنا", "لنبدأ", "هيا بنا")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
HEADING = re.compile(r"(^|\n)\s*(#{1,6}\s|\*\*[^*]{1,40}\*\*)")
MAX_WORDS_WITHOUT_BREAK = 120


def meta_leak(text: str) -> bool:
    body = book_index.normalise(text)
    return any(book_index.normalise(word) in body for word in META)


def apology_spam(text: str) -> bool:
    body = book_index.normalise(text)
    # «آسف» و«اسف» نفس الكلمة بعد التطبيع — بنعدّها مرة واحدة.
    markers = {book_index.normalise(word) for word in APOLOGY}
    return sum(body.count(marker) for marker in markers) >= 2


def filler_opener(text: str) -> bool:
    head = book_index.normalise(str(text or ""))[:80]
    return any(book_index.normalise(word) in head for word in FILLER)


def emoji_density(text: str) -> bool:
    return len(EMOJI.findall(str(text or ""))) > 3


def heading_spam(text: str) -> bool:
    return len(HEADING.findall(str(text or ""))) > 3


# الشكل بس: نسبة ملزوقة بكلام ثقة أو تحذير. «٢.٥٪ من المال» في الزكاة رقم
# مشروع. (١٧ ديسمبر ٢٠٢٦ — الوالد.)
CONFIDENCE = re.compile(
    r"(?:متأكدين منه|نسبة الثقة|درجة الثقة|ثقة)\s*[:~]?\s*\d{1,3}\s*[٪%]"
    r"|\d{1,3}\s*[٪%]\s*(?:ثقة|مؤكد|متأكد)"
    r"|⚠️[^\n]{0,40}\d{1,3}\s*[٪%]")


def confidence_disclaimer(text: str) -> bool:
    """نسبة ثقة أو «متأكدين منه» في رد الطالب — ممنوعة بأي رقم.

    «⚠️ النص ده متأكدين منه ~66٪» كان بيوصل للطالب، وده بيخلي التطبيق يبان
    مش واثق في كتبه. الضمان مكانه التغطية والحارس. (١٧ ديسمبر ٢٠٢٦ — قرار
    الوالد.)
    """
    return bool(CONFIDENCE.search(str(text or "")))


CONFIDENCE_LINE = re.compile(
    r"[^\n]*?(?:متأكدين منه|نسبة الثقة|درجة الثقة|⚠️)[^\n]*")


def strip_confidence(text: str) -> str:
    """يشيل سطر نسبة الثقة من الرد، أياً كان المسار اللي كتبه."""
    body = CONFIDENCE_LINE.sub("", str(text or ""))
    body = re.sub(r"[ \t]{2,}", " ", body)
    return re.sub(r"\n{3,}", "\n\n", body).strip()


SELF_CORRECTION = re.compile(
    r"(?:معلش|آسف|اسف|أعتذر|اعتذر)\s*[،,]?\s*"
    r"(?:سأصحح|سأصحّح|التصحيح|تصحيح|أصحح|اصحح)\s*[:.]?"
    r"|(?:^|\s)(?:التصحيح|أقصد|اقصد)\s*[:.]")


def self_correction(text: str) -> bool:
    """«معلش، سأصحّح» / «آسف، التصحيح» جوه الرد."""
    return bool(SELF_CORRECTION.search(str(text or "")))


def strip_self_correction(text: str) -> str:
    """يقطع كل اللي قبل علامة التصحيح ويسيب اللي بعدها.

    (١٧ ديسمبر ٢٠٢٦) «أقرب كوكب… هو المريخ… معلش، سأصحّح: المشتري»: الطالب
    بيقرا الغلط الأول، والصح بعده. القطع أحسن من الشيل.
    """
    body = str(text or "")
    match = SELF_CORRECTION.search(body)
    if match:
        tail = body[match.end():].lstrip(" :،,.-\n")
        if tail.strip():
            return re.sub(r"[ \t]{2,}", " ", tail).strip()
    cleaned = SELF_CORRECTION.sub("", body)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


GROUNDING_TALK = re.compile(
    r"(?:\(?[^\n()]*(?:من معرفتي العامة|النص اللي عندي|النص اللي اتشاركني|"
    r"مش من النص|من غير مصدر|ملاحظة:)[^\n()]*\)?)")


def strip_grounding_talk(text: str) -> str:
    """يشيل كلام الموديل عن مصدره («ده من معرفتي العامة، مش من النص»).

    الطالب مش محتاج يعرف الموديل شاف نص ولا لأ؛ السطر ده كان بيوصل في الرد.
    (١٧ ديسمبر ٢٠٢٦)
    """
    body = GROUNDING_TALK.sub(" ", str(text or ""))
    body = re.sub(r"[ \t]{2,}", " ", body)
    return re.sub(r"\n{3,}", "\n\n", body).strip()


BROKEN_PHRASES = (("محيط المحيط", "المحيط"), ("بحر البحر", "البحر"))


WIKI_LINK = re.compile(r"\[\[([^\]|]*)(?:\|([^\]]*))?\]\]")


def strip_wiki_links(text: str) -> str:
    """روابط الويكي بتوصل للطالب زي ما هي: «[[تصعيد]]»، «[[ماء|الماء]]»."""
    body = str(text or "")
    if "[[" not in body:
        return body
    cleaned = WIKI_LINK.sub(lambda m: (m.group(2) or m.group(1) or "").strip(), body)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def fix_broken_phrases(text: str) -> str:
    """«محيط المحيط الهادي» → «المحيط الهادي»: اسم متكرر مش اسم."""
    body = str(text or "")
    for broken, fixed in BROKEN_PHRASES:
        body = body.replace(broken, fixed)
    return body


SUBUNITS = ("سنت", "سنتات", "فلس", "قرش", "هللة", "هلله", "بيسة", "بيسه",
            "يوا", "يوة", "يوها")


def _source_states_equivalence(unit: str, src: str) -> bool:
    """المصدر بيقول التكافؤ نفسه (رقم + الوحدة)، مش الكلمة بس؟"""
    if not src:
        return False
    return bool(re.search(r"[0-9\u0660-\u0669]+\s*(?:من\s+)?" + re.escape(unit), src))


def drop_unverified_subunits(text: str, source: str) -> str:
    """وحدة نقدية فرعية مش في المصدر تتشال بجملتها.

    «١ يين = ١٠٠ سنت» غلط والين مالهاش وحدة فرعية، والمصدر مافيهوش الجملة
    دي. إجابة صح ومعاها تفصيلة غلط تفضل إجابة غلط. (١٧ ديسمبر ٢٠٢٦)
    """
    body = str(text or "")
    src = str(source or "")
    for unit in SUBUNITS:
        # «سنت» جوه «حسن» مش وحدة نقدية: الوحدة لازم تكون كلمة كاملة.
        if not re.search(r"(?<!\w)" + re.escape(unit) + r"(?!\w)", body):
            continue
        # «المصدر فيه الكلمة» مش دليل: مصدر بيتكلم عن تاريخ الين بيذكر
        # «سنت» وهو مش وحدة حالية. التكافؤ (رقم + وحدة) هو اللي لازم يكون
        # في المصدر. (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
        if _source_states_equivalence(unit, src):
            continue
        parts = re.split(r"(?<=[.!؟])\s+", body)
        kept = []
        for part in parts:
            if unit not in part:
                kept.append(part)
                continue
            # الوحدة غالبًا في قوس: «(1 يوا = 100 ين)» — بنشيل القوس ونسيب
            # الجملة، بدل ما نشيل الجواب كله. (١٧ ديسمبر ٢٠٢٦)
            trimmed = re.sub(r"[\(（][^)）]*" + re.escape(unit) + r"[^)）]*[\)）]",
                             " ", part).strip(" ،,.:؛")
            # «… الين الياباني، وفيها يوا (1 يوا = 100 ين)»: بعد شيل القوس
            # بيفضل «وفيها يوا» معلّق — بنشيل آخر جزء لو قصير.
            segments = [seg.strip() for seg in re.split(r"[،,]", trimmed) if seg.strip()]
            # خمس كلمات وصف («حسب التعريف القديم قبل الإصلاح») كانت بتخلي
            # الجزء المعلّق يفضل. (١٧ ديسمبر ٢٠٢٦)
            if len(segments) > 1 and len(segments[-1].split()) <= 6:
                segments = segments[:-1]
            trimmed = "، ".join(segments).strip()
            # الوحدة لسه في النص؟ يبقى الجملة نفسها هي اللي بتقول التكافؤ
            # الغلط، ومش بنبعتها نص جملة. (قبل كده كان مقارنة بـpart.strip()
            # والفرق كان نقطة آخر الجملة، فالجملة كانت بتعدّي كاملة.)
            if trimmed and unit not in trimmed:
                kept.append(trimmed)
        body = " ".join(kept).strip()
    return body


GENERAL_TARGET_WORDS = 80
GENERAL_HARD_WORDS = 110


def cap_general(text: str, hard: int = GENERAL_HARD_WORDS) -> str:
    """سقف طول الجواب العام، والقصّ عند آخر جملة مكتملة قبل السقف.

    (١٧ ديسمبر ٢٠٢٦) قياس: ٢٠٪ من كلمات الجواب الطويل (١٣٠-١٧٧) بره قاموس
    المنهج، والتشويه بيزيد مع الطول. جواب قصير أنفع لطالب على موبايل، وأقل
    عرضة للكلمة المشوهة. جواب المنهج مابيتقصّش: طوله من كتبه.
    """
    body = str(text or "")
    words = body.split()
    if len(words) <= hard:
        return body
    cut = " ".join(words[:hard])
    for sep in (".", "؟", "!", "\n"):
        idx = cut.rfind(sep)
        if idx >= int(len(cut) * 0.45):
            return cut[:idx + 1].strip()
    return cut.strip()


INTERNAL_LEAK = re.compile(
    r"(?:مفيش مقطع مطابق|عندك سؤالين في سطر واحد|ملاحظة سريعة|"
    r"ده مش سؤال واحد|سؤالك فيه أكتر من سؤال)")


def strip_internal_leak(text: str) -> str:
    """كلام داخلي بيوصل للطالب: «ملاحظة سريعة: عندك سؤالين…»."""
    body = str(text or "")
    if not INTERNAL_LEAK.search(body):
        return body
    parts = re.split(r"(?<=[.!؟])\s+", body)
    kept = [part for part in parts if not INTERNAL_LEAK.search(part)]
    return " ".join(kept).strip()


JUNK_TAIL = re.compile(
    r"(?:^|\n|\s)(?:قسيمة صغيرة|قسيمة|اكتب السؤال زي ما هو|ابعتلي السؤال|"
    r"ابعت السؤال|وضّح سؤالك|وضح سؤالك|جرب تسألني بطريقة تانية|"
    r"لو عايز، اكتب السؤال|عشان أقدر أساعدك تظبطه)"
)


def junk_tail(text: str) -> bool:
    """ذيل تعافي ملزوق على رد خلص: «قسيمة صغيرة: - اكتب السؤال زي ما هو»."""
    return bool(JUNK_TAIL.search(str(text or "")))


def strip_junk_tail(text: str) -> str:
    """يشيل الذيل ده من آخر الرد."""
    body = str(text or "")
    match = JUNK_TAIL.search(body)
    if not match:
        return body
    return body[:match.start()].rstrip(" \n-—")


def has_internal_marker(text: str) -> bool:
    """علامة داخلية وصلت للطالب: «[[تصعيد]]» أو أي رابط ويكي."""
    body = str(text or "")
    return "[[" in body or body.strip().startswith("تصعيد")


MARKER_WORD = re.compile(r"\[\[\s*تصعيد\s*\]\]|(?<![\u0621-\u064A])تصعيد(?:\s*\]\])?")
MARKER_TALK = re.compile(r"(?:مش محتاج تصعيد|مش محتاجة تصعيد|لا يحتاج تصعيد|"
                         r"الجواب مباشر|محتاج تصعيد)")


SOFT_REFUSAL = re.compile(
    # ١٧ ديسمبر ٢٠٢٦ — ١٧٩: «معلش،» و«آسف،» بالفاصلة كانوا بيعدّوا، و«مقدرش
    # أساعدك» ماكانتش في القايمة أصلاً.
    r"^\s*(?:(?:معلش|آسف|اسف|للأسف|للاسف|بصراحة)\s*[،,]?\s*)?"
    r"(?:مش هقدر أساعدك|مش هقدر أساعد|مش هساعدك|مش هساعد|مش هقدر|"
    r"مش ممكن أساعدك|مش ممكن أساعد|مش هعرف أساعدك|مش هقدر أفيدك|"
    r"لا أستطيع مساعدتك|مش هقدر أفيد|"
    # ١٧ ديسمبر ٢٠٢٦ — أربع صيغ كانت بتعدّي وتسيب الطالب واقف عند «لأ»:
    r"مش هقدر أجاوبك|ده مش من اختصاصي|"
    r"آسف مقدرش أساعدك|اسف مقدرش أساعدك|مقدرش أساعدك|مش من اختصاصي)"
    r"[^.؟!\n،]*[.؟!\n،]")


def strip_soft_refusal(text: str) -> str:
    """جملة رفض في الأول وبعدها جواب مفيد: الرفض بيتشال.

    «مش هقدر أساعدك في تغيير إيميلي المسجّلة بيه…» ثم خطوات التغيير — أول
    سطر بيقول لأ والباقي بيقول آه، والطالب بيقف عند أول سطر.
    (١٧ ديسمبر ٢٠٢٦ — قرار الوالد.)
    """
    body = str(text or "")
    if not SOFT_REFUSAL.match(body):
        return body
    rest = SOFT_REFUSAL.sub("", body, count=1).strip(" ،,")
    # سبب الرفض («لأن ده مش حاجة تقدر أسويها من هنا —») مش جواب برضه.
    rest = re.sub(r"^(?:لأن|لان|علشان|عشان|لإن)[^—.،]*[—.،]\s*", "", rest).strip()
    for lead in ("بس ", "لكن ", "ولكن "):
        if rest.startswith(lead):
            rest = rest[len(lead):].lstrip()
            break
    rest = re.sub(r"،(?=\S)", "، ", rest)
    # اللي فاضل لازم يبقى جواب فعلاً؛ لو مش فاضل حاجة، الرفض هو الرد.
    return rest if len(rest) >= 25 else body


STITCH_ONLY_REFUSAL = "مش قادر أتأكد من اللي لقيته، فمش هبعته."

MOTION_VERBS = ("يرتفع", "ترتفع", "ينخفض", "تنخفض", "يزيد", "تزيد",
                "يقل", "تقل")
DISTANCE_UNITS = ("كيلومتر", "كم ", "ميل")


def _absurd_change(clause: str) -> bool:
    """مسافة بالآلاف مع فعل تغيّر = جملة ملزوقة. والتغيّر السنوي ب١٠٠ كم كمان."""
    number = re.search(r"(\d[\d\u066c,.]*)", clause)
    if not number:
        return False
    digits = re.sub(r"[^\d]", "", number.group(1))
    if not digits:
        return False
    value = int(digits)
    annual = any(word in clause for word in
                 ("كل سنه", "كل سنة", "سنويا", "سنويًا", "في السنه", "في السنة"))
    return value >= 1000 or (annual and value >= 100)


def drop_unrelated_motion_clause(text: str, question: str = "") -> str:
    """جملة فرعية فيها فعل تغيّر + مسافة كبيرة ومابتذكرش موضوع السؤال: تتشال."""
    body = str(text or "")
    if not body.strip():
        return body
    asked = {word.strip(".,!:;()«»\"'؟،") for word in str(question or "").split()}
    asked = {word for word in asked if len(word) >= 3}
    # «15,500» فيها فاصلة: لو قسّمنا عليها، فعل التغيّر والوحدة يقعوا في
    # مقطعين مختلفين والقاعدة ماتشتغلش.
    body = re.sub(r"(?<=\d),(?=\d)", "\u066c", body)
    pieces = re.split(r"(?<=[.؟!])\s+", body)
    kept = []
    for piece in pieces:
        clauses = []
        for part in re.split(r"(?<=[،,])\s*", piece):
            # «و» حرف عطف عادي جوه العبارة («المشتري وزحل»)، وحدود جملة لما
            # اللي بعدها يبدأ بفعل أو بضمير + فعل («ويرتفع»، «وهو يزيد»).
            # ١٧ ديسمبر ٢٠٢٦ — ١٨٠: اللزقة المتصلة بـ«و» كانت بتعدّي.
            clauses.extend(re.split(r"\s+(?=و(?:[يت]|هو|هي))", part))
        good = []
        for clause in clauses:
            has_motion = any(verb in clause for verb in MOTION_VERBS)
            has_distance = any(unit in clause for unit in DISTANCE_UNITS)
            shares = any(word in clause for word in asked) if asked else True
            # ١٧ ديسمبر ٢٠٢٦ — ١٧٩: «المحيط الهادي يرتفع نحو 15,500 كيلومتر»
            # بتذكر «المحيط» اللي في السؤال، فقاعدة «مش بيشارك الموضوع» كانت
            # بتسيبها. التغيّر بالآلاف مش تغيّر، ده لزقة — مهما كان موضوعها.
            absurd = has_distance and _absurd_change(clause)
            if has_motion and has_distance and (not shares or absurd):
                continue
            good.append(clause)
        joined = "".join(good).strip().rstrip("،,").strip()
        if joined:
            kept.append(joined)
    joined = " ".join(kept).strip()
    joined = re.sub(r"(،)(?=\S)", r"\1 ", joined)
    # ١٧ ديسمبر ٢٠٢٦ — قرار الوالد: لو اللزقة كانت الرد كله، مفيش حاجة تتسلّم.
    # الرجوع للنص الأصلي كان بيسلّم جملة غلط؛ الفاضي معناه «مفيش حاجة أأكّدها»،
    # واللي بيستقبله بيحوّله لرفض. الطالب اللي بيسمع «مش هبعته» بيدوّر في
    # مكان تاني؛ الطالب اللي بيسمع «المحيط الهادي يزيد 15,500 كيلومتر كل سنة»
    # بيحفظ معلومة غلط لآخر عمره.
    return joined.replace("\u066c", ",")


def strip_marker_token(text: str) -> str:
    """علامة «تصعيد» ككلمة داخلية تتشال، و«التصعيد الدرامي» تفضل.

    قبل كده الأقواس كانت بتتشال والكلمة تفضل: «أوتاوا تصعيد.» (١٧ ديسمبر ٢٠٢٦)
    """
    body = str(text or "")
    if "تصعيد" not in body:
        return body
    parts = re.split(r"(?<=[.!؟])\s+", body)
    kept = []
    for part in parts:
        if MARKER_TALK.search(part):
            continue
        kept.append(part)
    body = " ".join(kept)
    body = MARKER_WORD.sub(" ", body)
    body = re.sub(r"\s+([.,،!؟])", r"\1", body)
    return re.sub(r"[ \t]{2,}", " ", body).strip()


UNGROUNDED_SELFREPORT = re.compile(
    r"(?:من معرفتي العامة|مش من مصدر|مفيش مصدر|على حد علمي، وده مش من مصدر)")


def strip_ungrounded_selfreport(text: str) -> str:
    """جملة بتقول عن نفسها إنها مش من مصدر: ماتطلعش أصلاً في رد مسنود."""
    body = str(text or "")
    if not UNGROUNDED_SELFREPORT.search(body):
        return body
    parts = re.split(r"(?<=[.!؟])\s+", body)
    kept = [part for part in parts if not UNGROUNDED_SELFREPORT.search(part)]
    return " ".join(kept).strip()




PREMISE_OPENERS = (
    "في التفكير الشائع", "في الاعتقاد الشائع", "كان يظن", "كان يُظن", "كان يقال",
    "كانوا بيقولوا", "كانوا يقولوا", "كان الناس فاكرين", "كان الناس يظنون",
    "كان معروف ان", "كان معروف أن", "في الماضي كانوا", "كان يعتقد", "كان يُعتقد",
    "اعتقد الناس", "ظن الناس", "ظن البعض", "فاكرين ان", "فاكرين أن", "قديما كان",
    "قديماً كان", "في الماضي كان", "زمان كان", "سابقا كان", "سابقًا كان",
)

# «كانت العملة القديمة في اليابان الروبل»: الشكل كانت + وصف قديم، مش «كانت في
# التفكير الشائع». (١٧ ديسمبر ٢٠٢٦)
OLD_SHAPE = re.compile(
    r"^\s*كان(?:ت|وا)?\s+\S+\s+(?:القديم|القديمة|السابق|السابقة|اللي فات)\b")



def strip_false_premise(text: str) -> str:
    """جملة بتفتح بمقدمة غلط («كانت سيدني في التفكير الشائع») بتتشال.

    (١٧ ديسمبر ٢٠٢٦) الطالب مش محتاج يعرف الغلط الأول؛ الجملة اللي فيها
    المقدمة الغلط هي اللي بتفضل في دماغه.
    """
    body = str(text or "")
    if not body:
        return body
    parts = re.split(r"(?<=[.!؟])\s+", body)
    kept = []
    for part in parts:
        norm = _norm_words(part)
        if OLD_SHAPE.search(part) or any(_norm_words(marker) in norm
                                         for marker in PREMISE_OPENERS):
            # الجملة ممكن تشيل الجواب معاها («… لكن عاصمتها كانبرا»): بنقطع
            # المقدمة الغلط ونسيب اللي بعد علامة التصحيح.
            cut = 0
            for marker in CORRECTION_MARKERS:
                index = norm.find(_norm_words(marker))
                if index > 0:
                    cut = max(cut, index)
            if not cut:
                comma = max(part.rfind("،"), part.rfind(","))
                if comma > 0:
                    cut = comma + 1
            if cut:
                kept.append(part[cut:].strip())
            continue
        kept.append(part)
    return " ".join(kept).strip()


CORRECTION_MARKERS = ("لكن", "الحقيقة", "في الحقيقة", "الصح", "الواقع",
                      "إلا إن", "الا ان", "بس")


def _norm_words(text: str) -> str:
    body = str(text or "").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    return body.replace("ى", "ي").replace("ة", "ه")


NEGATIONS = ("ليست", "ليس", "غير", "مش", "لا يجوز", "ممنوع")
STOP_WORDS = {"هي", "هو", "في", "من", "على", "ان", "أن", "إن", "اللي", "ده",
              "دي", "كان", "كانت", "يعني", "كمان", "بس", "لكن"}


def _content_words(text: str) -> set[str]:
    words = re.findall(r"[\u0621-\u064A]{3,}", _norm_words(text))
    return {word for word in words if word not in STOP_WORDS}


def _numbers(text: str) -> set[str]:
    body = str(text or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    return set(re.findall(r"[0-9]+", body))


def drop_contradictions(text: str) -> str:
    """جملة بتناقض جملة قبلها في نفس الرد بتتشال — التانية هي الغلط."""
    body = str(text or "")
    if not body:
        return body
    parts = [part for part in re.split(r"(?<=[.!؟])\s+", body) if part.strip()]
    kept = []
    for part in parts:
        if kept and _contradicts(part, kept):
            continue
        kept.append(part)
    return " ".join(kept).strip()


def _contradicts(candidate: str, kept: list) -> bool:
    words = _content_words(candidate)
    if not words:
        return False
    negative = any(marker in _norm_words(candidate) for marker in NEGATIONS)
    numbers = _numbers(candidate)
    for previous in kept:
        previous_words = _content_words(previous)
        if not previous_words:
            continue
        shared = words & previous_words
        overlap = len(shared) / max(1, min(len(words), len(previous_words)))
        if overlap < 0.6:
            continue
        if negative != any(marker in _norm_words(previous) for marker in NEGATIONS):
            return True
        previous_numbers = _numbers(previous)
        if numbers and previous_numbers and numbers != previous_numbers:
            return True
        # نفس الموضوع ونفس العلاقة بقيمة مختلفة: كل جملة فيها كلمة مش في
        # التانية («كانبرا» مقابل «سيدني»، «ركعتان» مقابل «ثلاث»).
        if overlap >= 0.6 and (words - previous_words) and (previous_words - words):
            return True
    return False
def wall_of_text(text: str) -> bool:
    body = str(text or "")
    return len(book_index.words_of(body)) > MAX_WORDS_WITHOUT_BREAK and "\n" not in body


def notes(reply: str) -> list[dict]:
    out = []
    if meta_leak(reply):
        out.append({"kind": "meta", "text": "الرد بيتكلم عن نفسه كذكاء اصطناعي — "
                                            "اتكلم عن المادة بس."})
    if apology_spam(reply):
        out.append({"kind": "apology", "text": "اعتذار متكرر في نفس الرد — اعتذار "
                                               "واحد كفاية أو بلاش."})
    if filler_opener(reply):
        out.append({"kind": "filler", "text": "بداية بحشو («بالطبع/سؤال رائع») — "
                                              "ابدأ بالإجابة."})
    if self_correction(reply):
        out.append({"kind": "self_correction", "text": "تصحيح ذاتي جوه الرد."})
    if confidence_disclaimer(reply):
        out.append({"kind": "confidence", "text": "نسبة ثقة أو «متأكدين منه» في "
                                                  "الرد — ممنوعة، الرد يا إجابة يا مش متأكد."})
    if emoji_density(reply):
        out.append({"kind": "emoji", "text": "إيموجي كتير في رد دراسي — قلّل."})
    if heading_spam(reply):
        out.append({"kind": "headings", "text": "عناوين كتير في رد قصير — عناوين أقل."})
    if wall_of_text(reply):
        out.append({"kind": "wall", "text": "رد طويل في كتلة واحدة — قسّمه أسطر/نقاط."})
    if has_internal_marker(reply):
        out.append({"kind": "marker", "text": "علامة داخلية ([[تصعيد]]/رابط ويكي) في الرد — تتشال."})
    if junk_tail(reply):
        out.append({"kind": "junk_tail", "text": "ذيل تعافي ملزوق على رد خلص — يتشال."})
    return out


class DeltaScrubber:
    """ينضّف كل جزء من الرد المتدفّق قبل ما يوصل للطالب.

    العلامة «[[تصعيد]]» ممكن تتقسم على إطارين («[[تصع» + «يد]]»)، فالتنضيف
    لإطار واحد مش كفاية: الجزء اللي فيه «[[» من غير «]]» بيتحجز لحد ما
    يكمّل أو يتشال. (١٧ ديسمبر ٢٠٢٦ — العلامة طلعت في رد طالب.)
    """

    OPEN = "[["

    def __init__(self) -> None:
        self._tail = ""

    def feed(self, chunk: str) -> str:
        body = self._tail + str(chunk or "")
        self._tail = ""
        start = body.rfind(self.OPEN)
        if start != -1 and "]]" not in body[start:]:
            self._tail = body[start:]
            body = body[:start]
        body = strip_marker_token(strip_wiki_links(body))
        return body

    def flush(self) -> str:
        """آخر الرد: جزء علامة مقطوع بيتشال، مش بيتعرض."""
        self._tail = ""
        return ""

    def reset(self) -> None:
        self._tail = ""


# 18 Dec 2026 - the campaign found replies with a full stop glued to the next
# letter: "هو السهم.أسرع حيوان...". Not two adjacent frames (that is fixed in
# `frame`), this is the model's own text: one sentence ends with a full stop and
# the next starts with a letter, no space. A full stop before a decimal digit
# (120.5) is not a sentence end, so the rule only fires before Arabic letters.
_SENTENCE_GLUE = re.compile(r"(?<=[.؟!])(?=[\u0621-\u064a])")


def space_sentence_boundaries(text: str) -> str:
    """Put the space back between a sentence end and the letter after it."""
    return _SENTENCE_GLUE.sub(" ", str(text or ""))

# ذيل بيتكلم عن مصدر الجواب: بيتشال من آخره بس، مش من أول السطر — عشان
# ماتشيلش الإجابة نفسها معاه. («كانبيرا هي عاصمة أستراليا، وده من معرفتي
# العامة، مش من مصدر لقيته» -> «كانبيرا هي عاصمة أستراليا».)
_GROUNDING_TAIL = re.compile(
    r"\s*[،,]?\s*(?:و?ده|و?دي|و?هذا)?\s*(?:من معرفتي العامة|مش من مصدر لقيته|"
    r"مش من مصدر|من غير مصدر|على حد علمي)[^.!؟\n]*[.!؟]?\s*$"
)


_GROUNDING_HEAD = re.compile(
    r"^\s*(?:من معرفتي العامة|على حد علمي|من غير مصدر)\s*[:،,]\s*"
)


def strip_grounding_tail(text: str) -> str:
    """يشيل تعليق المصدر من آخر الرد أو أوله، ويسيب الإجابة زي ما هي."""
    body = str(text or "").strip()
    cleaned = _GROUNDING_HEAD.sub("", body)
    cleaned = _GROUNDING_TAIL.sub("", cleaned).strip()
    return cleaned or body
