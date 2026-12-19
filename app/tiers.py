"""الدرجات: ثلاث سرعات للرد، كلها من المزوّدين المجانيين الموجودين.

الفكرة مأخوذة من CianaParrot (MIT) لكن مكتوبة من الأول على السجل بتاعنا:
بدل ما نبني عميل LangChain جديد، الدرجة = ترتيب مزوّدين موجودين + موديل
مختلف لو المزوّد بيسمح. مفيش dependency جديدة، ومفيش مزوّد مدفوع.

- fast: أسرع رد ممكن (مزوّد بلا مفتاح وبموديل سريع) — للمحادثة القصيرة.
- standard: الترتيب العادي (اللي شغال من الأول).
- deep: أقوى موديل مجاني متاح — للتفكير والكود والحسابات.
"""

from __future__ import annotations

from typing import Any

# ترتيب كل درجة: مفاتيح من model_registry.ENTRIES.
TIERS: dict[str, dict[str, Any]] = {
    "fast": {
        "label": "سريع",
        # pollinations مكسور من عندهم دلوقتي (اسم الموديل مرفوض)، فالسريع
        # بيبدأ من kilo المجهول. (١٦ ديسمبر ٢٠٢٦)
        "keys": ["kilo"],
        "model": None,
    },
    "standard": {
        "label": "عادي",
        # سلسلة واحدة بالأمر: كلاودفلير ← OVH ← Kilo ← Horde ← pollinations.
        # كل واحد بيفشل بينط للي بعده من غير ما الطالب يحس.
        # ١٦ ديسمبر ٢٠٢٦: اتشالوا من السلسلة لأنهم مش متظبّطين أو مكسورين
        # (custom · pollinations · ovh · ollama-local) — الوجود بتاعهم كان
        # بيلخبط محاسبة الحصص ويوهم إن عندنا ٩ مزوّدين.
        # ١٧ ديسمبر ٢٠٢٦ — الترتيب ده قرار خصوصية قبل سرعة: المزوّدين اللي
        # بلا مفتاح (kilo بيسجّل البرومبت، horde متطوّعين بيشوفوه) كانوا
        # تاني وتالت، وقبلهم groq. الترتيب الجديد: gemini ثم groq (مزوّدان
        # بمفتاح)، وبعدهم cloudflare، وكيلو وهورد آخر ملجأ. راجع
        # docs/PRIVACY-ROUTING.md لتصنيف no_train/train/open.
        "keys": ["gemini", "groq", "cloudflare", "kilo", "horde"],
        "model": None,
    },
    "deep": {
        "label": "عميق",
        "keys": ["gemini", "groq", "cloudflare", "kilo", "horde"],
        "model": None,
    },
}
# /rescue: مش درجة ترتيب — دي إذن صريح بتخطي حاجز الحصص اليومي.
RESCUE_TIER = "rescue"
DEFAULT_TIER = "standard"

# علامة بيبعتها الموديل لما يحتاج درجة أعمق. البديل عن حلقة أدوات كاملة في
# مسار الشات المتدفّق: الموديل بيكتب العلامة، وإحنا بنعيد الطلب على deep.
ESCALATION_MARKER = "[[تصعيد]]"

ESCALATION_HINT = (
    "لو السؤال محتاج تفكير أعمق (كود، حساب، تحليل، قرار) وانت على درجة سريعة "
    "أو عادية، اكتب " + ESCALATION_MARKER + " لوحدها كأول حاجة في ردك وبس، "
    "ومن غير أي كلام تاني. هيتعاد السؤال على درجة أعمق."
)


def normalise(tier: str | None) -> str:
    """اسم درجة صالح، أو الافتراضي لو القيمة مش معروفة."""
    chosen = str(tier or "").strip().lower()
    if chosen == RESCUE_TIER:
        return RESCUE_TIER
    return chosen if chosen in TIERS else DEFAULT_TIER


def label(tier: str | None) -> str:
    return TIERS[normalise(tier)]["label"]


def chain(tier: str | None) -> list[Any]:
    """مزوّدين الدرجة بالترتيب، من غير تكرار، وبس اللي ينفع نبعتله دلوقتي."""
    from app import model_registry

    chosen = normalise(tier)
    if chosen == RESCUE_TIER:
        # الإذن الصريح: كل المزوّدين المتاحين بالترتيب، من غير تصفية درجة.
        return model_registry.usable()
    keys = TIERS[chosen]["keys"]
    available = model_registry.usable()
    if not keys:
        return available
    by_key = {entry.key: entry for entry in available}
    ordered = [by_key[key] for key in keys if key in by_key]
    # اللي مش في القائمة الصريحة بيتحط بعدهم بدل ما يضيع (مزوّد جدبد أو
    # مزوّد اتضاف للاختبار): الترتيب الصريح أولوية، والباقي احتياطي.
    seen = {entry.key for entry in ordered}
    ordered += [entry for entry in available if entry.key not in seen]
    # لو مفيش ولا مزوّد من الدرجة متاح، بنرجع للترتيب العادي بدل ما الرد يقع.
    return ordered or available


def describe() -> list[dict[str, str]]:
    return [{"key": key, "label": value["label"]} for key, value in TIERS.items()]
