"""ميزان عمق التفكير حسب المادة (حصاد ChatGPT #2612).

المشكلة: نفس العمق لكل الأسئلة — مسألة رياضيات محتاجة تعويض وتحقق، ونص بلاغي
محتاج شاهد من النص، وحكم فقهي محتاج مصدر. الحل: جدول مواد ← عمق، وسطر نظام
بيقول الموديل يتحقق من إيه، وميزانية الدور بتتظبط على المادة.
"""
from __future__ import annotations

SUBJECTS = {
    "رياضيات": ("رياضيات", "حساب", "معادلة", "جبر", "هندسة", "مساحة", "محيط", "كسر"),
    "كيمياء": ("كيمياء", "معادلة كيميائية", "تفاعل", "ذرة", "مول", "تكافؤ"),
    "فيزياء": ("فيزياء", "سرعة", "تسارع", "قوة", "طاقة", "دائرة كهربية"),
    "أحياء": ("أحياء", "خلية", "انقسام", "وراثة", "تنفس", "بناء ضوئي"),
    "نحو": ("نحو", "إعراب", "أعرب", "مبتدأ", "خبر", "مفعول", "جملة"),
    "بلاغة": ("بلاغة", "استعارة", "تشبيه", "كناية", "مجاز", "صورة"),
    "فقه": ("فقه", "حكم", "حلال", "حرام", "واجب", "صلاة", "صوم", "زكاة"),
    "إنجليزي": ("إنجليزي", "انجليزي", "english", "translate", "ترجم"),
}

# المادة ← (فحوصات، مرور تحقق، اللي لازم يتحقق منه)
DEPTH = {
    "رياضيات": (5, 2, "التعويض في النتيجة، وحدود الحل، والحالات الطرفية"),
    "كيمياء": (4, 2, "حفظ الذرات على الطرفين والوحدات"),
    "فيزياء": (4, 2, "الوحدات واتجاه الكمية والزمن"),
    "أحياء": (3, 1, "المصطلح ووظيفته في الرسم أو الجدول"),
    "نحو": (4, 1, "الدور الإعرابي وعلامته"),
    "بلاغة": (3, 1, "شاهد من النص نفسه على الصورة"),
    "فقه": (3, 1, "المصدر أو الدليل، وممنوع الفتوى من غير مصدر"),
    "إنجليزي": (3, 1, "المعنى في السياق والقواعد"),
    "عام": (3, 1, ""),
}


def _tokens(question: str) -> set:
    """كلمات السؤال كاملة، مش أي جزء من كلمة.

    «فاعل» جوه «التفاعل» كانت بتدي مادة نحو لسؤال كيمياء هنا كمان، وده
    بيغذي تلميح العمق. نفس قاعدة rag_chat.subject_of. (١٧ ديسمبر ٢٠٢٦)
    """
    import re as _re

    body = str(question or "").lower()
    out = set()
    for raw in _re.findall(r"[^\s]+", body):
        word = raw.strip("؟?.,!:؛،«»()")
        if not word:
            continue
        out.add(word)
        for clitic in ("وال", "بال", "كال", "فال", "لل", "ال"):
            if word.startswith(clitic) and len(word) > len(clitic) + 1:
                out.add(word[len(clitic):])
    return out


def subject_of(question: str) -> str:
    """المادة من كلام السؤال — «عام» لو مفيش إشارة."""
    tokens = _tokens(question)
    best, hits = "عام", 0
    for subject, words in SUBJECTS.items():
        count = sum(1 for word in words if str(word).lower() in tokens)
        if count > hits:
            best, hits = subject, count
    return best


def depth_for(subject: str) -> tuple[int, int, str]:
    """(فحوصات، مرور تحقق، نص اللي لازم يتحقق منه) للمادة."""
    return DEPTH.get(str(subject or "عام"), DEPTH["عام"])


def hint_for(question: str) -> str:
    """سطر نظام — فاضي للمادة العامة بلا نص تحقق."""
    subject = subject_of(question)
    checks, passes, what = depth_for(subject)
    if not what:
        return ""
    return (f"المادة: {subject}. العمق المطلوب: {checks} فحوصات و{passes} مرور تحقق — "
            f"لازم تتحقق من {what} قبل ما تسلّم الجواب.")


def budget_for(question: str, tier: str = ""):
    """ميزانية الدور حسب المادة (والطبقة العميقة بتزوّد)."""
    from app.brain import reasoning_budget

    subject = subject_of(question)
    checks, passes, _what = depth_for(subject)
    budget = reasoning_budget.TurnBudget(max_checks=checks, max_passes=passes)
    if str(tier or "").strip().lower() == "deep":
        budget.max_checks += 2
        budget.max_passes += 1
    return budget
