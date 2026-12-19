"""سجل مزوّدي الموديل: عشرة، مرتّبين، وبيتنقلوا لوحدهم لو واحد وقع.

قاعدة صاحب الحساب: مجاني بس، والبحث/الرد مايقفش. فالسجل بيرتّب:
١) المزوّد الشغال بلا مفتاح (Pollinations — متحقق منه بطلب حقيقي).
٢) المزوّدون اللي عندهم مفتاح محفوظ أو في البيئة (جيميناي، جروق…).
٣) الباقي احتياطي مش متأكد — **مش بيتبعت له طلب** لحد ما يتأكد.

كل عنصر بيقول بصراحة: بيدّي إيه مجانًا، محتاج مفتاح ولا لأ، ومتحقق ولا لأ.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable

# الحدود المجانية بتتغير من عند المزوّد. اللي مكتوب هنا وصف مختصر، والرقم
# الرسمي في صفحة المزوّد — مش بنكتب رقم من عندنا.
FREE_KEYLESS = "مجاني بلا مفتاح"
FREE_TIER = "طبقة مجانية بمفتاح"


@dataclass
class Entry:
    key: str
    label: str
    free_how: str
    needs_key: bool
    verified: bool
    env: str = ""            # متغيّر البيئة للمفتاح
    env_aliases: tuple[str, ...] = ()   # أسماء بديلة لنفس المفتاح
    base_url: str = ""
    model: str = ""
    note: str = ""
    build: Callable[[str], Any] | None = None
    ok: int = 0
    fail: int = 0
    consecutive_fails: int = 0
    last_block_at: float | None = None
    # مزوّد قال إن مخصصه اليومي خلص: بيتقفل لباقي اليوم بدل ما السلسلة
    # تجرّبه كل سؤال وتدفع تمن محاولة ميتة. (١٩ ديسمبر ٢٠٢٦)
    blocked_until: float = 0.0
    blocked_reason: str = ""

    def key_value(self, credential: str = "prod") -> str:
        """مفتاح المزوّد. `credential="test"` بيقرا `<ENV>_TEST` الأول.

        ١٦ ديسمبر ٢٠٢٦ — أحمد: تجاربنا هي اللي بتخلص حصة الإنتاج. الفصل ده
        بيخلي حساب اختبار يمشي على مفاتيح لوحده، والإنتاج على مفاتيحه.
        """
        names = ((self.env,) + tuple(self.env_aliases))
        if credential == "test":
            for name in names:
                if not name:
                    continue
                value = os.environ.get(name + "_TEST", "").strip()
                if value:
                    return value
            # مفيش مفتاح اختبار: بنرجع فاضي عشان الإنتاج مايتلوّثش بتجاربنا.
            return ""
        for name in names:
            if not name:
                continue
            value = os.environ.get(name, "").strip()
            if value:
                return value
        return ""

    @property
    def available(self) -> bool:
        if not self.needs_key:
            return True
        return bool(self.key_value())

    @property
    def success_rate(self) -> float:
        total = self.ok + self.fail
        return (self.ok / total) if total else 0.0


def _pollinations(api_key: str = ""):
    from app.providers import PollinationsProvider

    return PollinationsProvider()


def _gemini(api_key: str):
    from app.providers import GeminiProvider

    return GeminiProvider(api_key)


def _groq(api_key: str):
    from app.providers import GroqProvider

    return GroqProvider(api_key)


def _kilo(api_key: str):
    from app.providers import KiloProvider

    return KiloProvider(api_key)


def _ovh(api_key: str):
    from app.providers import OvhProvider

    return OvhProvider(api_key)


def _horde(api_key: str):
    from app.providers import HordeProvider

    return HordeProvider(api_key)


def _cloudflare(api_key: str):
    from app.providers import CloudflareProvider

    return CloudflareProvider(api_key)


def _openai_compatible(entry: Entry):
    def build(api_key: str):
        from app.brain.client import OpenAIChatClient

        return OpenAIChatClient(base_url=entry.base_url, api_key=api_key,
                                model=entry.model)

    return build


ENTRIES: list[Entry] = [
    Entry("pollinations", "Pollinations (بلا مفتاح)", FREE_KEYLESS, needs_key=False,
          verified=True, base_url="https://text.pollinations.ai/openai",
          model="openai-fast", build=_pollinations,
          note="متحقق: بيرد عربي فعليًا في ~0.3 ثانية، وبلا تسجيل"),
    Entry("cloudflare", "Cloudflare Workers AI", FREE_TIER, needs_key=True,
          verified=True, env="CLOUDFLARE_API_TOKEN",
          env_aliases=("KEMET_CF_TOKEN", "KEMET_IMAGE_CF_TOKEN"),
          base_url="https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/",
          model="@cf/meta/llama-3.1-8b-instruct-fp8-fast", build=_cloudflare,
          note="متحقق حي ١٦ ديسمبر ٢٠٢٦: رد عربي كامل على نفس نص كيميت اللي "
               "Pollinations بيرفضه · ١٠٬٠٠٠ نيورون/يوم من توثيق كلاودفلير · "
               "محتاج CLOUDFLARE_ACCOUNT_ID كمان · ١٧ ديسمبر ٢٠٢٦: الافتراضي "
               "بقى llama-3.1-8b-fp8-fast (~٢٢ نيورون للإجابة ⇒ ~٤٥٠/يوم) "
               "وqwen3.8-27b (~١٩٨ ⇒ ~٥٠/يوم) محجوز للسؤال اللي محتاج "
               "استدلال وكموديل احتياطي — القرار ده للوالد: السعة في المركز "
               "الرابع في السلسلة أهم من جودة موديل مش أول واحد."),
    Entry("kilo", "Kilo Gateway (بلا مفتاح)", FREE_KEYLESS, needs_key=False,
          verified=True, base_url="https://ai-gateway.kilo.ai/api/v1",
          model="upstage/solar-mini-4-5-free", build=_kilo,
          note="متحقق حي ١٦ ديسمبر ٢٠٢٦ بلا مفتاح: 200 في ٣.٧ ثانية ورد عربي "
               "كامل على سؤال العصبات. التحويل kilo-auto/free بيروح موديل "
               "تفكير بيرجع content فاضي (finish=length) — استخدم موديل "
               "مسمّى مجاني. مسارات مجانية بتسجّل البرومبت: تتأكد قبل داتا طلبة."),
    Entry("ovh", "OVHcloud AI Endpoints (بلا مفتاح)", FREE_KEYLESS, needs_key=False,
          verified=False, base_url="https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
          model="Meta-Llama-3_3-70B-Instruct", build=_ovh,
          note="اتجرب ١٦ ديسمبر ٢٠٢٦: GET /models → 403 (محتاج OAuth) · "
               "POST /chat/completions → 429 rate limit من الـIP. متسجل في "
               "السلسلة عشان يشتغل لو المفتاح اتظبط، والانتقال بيلقطه لو رفض."),
    Entry("horde", "AI Horde (بلا مفتاح)", FREE_KEYLESS, needs_key=False,
          verified=True, base_url="https://oai.aihorde.net/v1",
          model="koboldcpp/Apertus-v1.5-8B", build=_horde,
          note="متحقق حي ١٦ ديسمبر ٢٠٢٦: 200 في ٤ ثواني ورد عربي (بمفتاح "
               "مجهول 0000000000). تحذير: عمالة متطوعين — البرومبت ممكن يبان، "
               "فمكانه آخر السلسلة قبل pollinations."),
    Entry("gemini", "Gemini (Google AI Studio)", FREE_TIER, needs_key=True,
          verified=True, env="KEMET_GEMINI_KEY",
          base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
          model="gemini-3.5-flash-lite", build=_gemini,
          # ١٧ ديسمبر ٢٠٢٦: hydrogen مجاني بس ٢٠ RPD، و٣٫٥ فلاش-لايت ٥٠٠ RPD
          # (لوحة الحدود في AI Studio لمشروع kemet). الموديل لازم يطابق مفتاح
          # config/provider_limits.json عشان السقف المعلن يتطبق فعلًا.
          note="٣٫٥ فلاش-لايت: ٥٠٠ RPD مجانًا (AI Studio، ١٧ ديسمبر ٢٠٢٦)"),
    Entry("groq", "Groq", FREE_TIER, needs_key=True, verified=False,
          env="KEMET_GROQ_API_KEY", env_aliases=("KEMET_GROQ_KEY", "GROQ_API_KEY"),
          base_url="https://api.groq.com/openai/v1",
          # ١٦ ديسمبر ٢٠٢٦: الموديل لازم يطابق اللي في config/provider_limits.json،
          # وإلا الحدود المعلنة (١٠٠/يوم · ١٠/دقيقة · ٨٠٠٠ توكن/دقيقة) ماتتطبقش
          # وبنرجع للحاجز المتحفظ (٥٠/يوم) — وده اللي خلّى groq يتشال من السلسلة.
          model="openai/gpt-oss-120b", build=_groq,
          note="طبقة مجانية معروفة، والحدود المعلنة في config/provider_limits.json"),
    Entry("openrouter-free", "OpenRouter (موديلات :free)", FREE_TIER, needs_key=True,
          verified=False, env="KEMET_OPENROUTER_KEY",
          base_url="https://openrouter.ai/api/v1", model="meta-llama/llama-3.3-70b-instruct:free",
          note="موديلات لاحقة بـ:free — مش متأكد من حدودها الحالية"),
    Entry("cerebras", "Cerebras", FREE_TIER, needs_key=True, verified=False,
          env="KEMET_CEREBRAS_KEY", base_url="https://api.cerebras.ai/v1",
          model="llama-3.3-70b",
          note="فيه طبقة مجانية للتجربة — مش متأكد من شروطها الحالية"),
    Entry("github-models", "GitHub Models", FREE_TIER, needs_key=True, verified=False,
          env="KEMET_GITHUB_TOKEN", base_url="https://models.inference.ai.azure.com",
          model="gpt-4o-mini",
          note="مجاني بحساب GitHub — مش متأكد من الحدود"),
    Entry("mistral", "Mistral (La Plateforme)", FREE_TIER, needs_key=True, verified=False,
          env="KEMET_MISTRAL_KEY", base_url="https://api.mistral.ai/v1",
          model="mistral-small-latest",
          note="فيه طبقة تجربة مجانية — مش متأكد إنها مش بتنتهي"),
    Entry("huggingface", "Hugging Face Inference", FREE_TIER, needs_key=True, verified=False,
          env="KEMET_HF_TOKEN", base_url="https://router.huggingface.co/v1",
          model="meta-llama/Llama-3.3-70B-Instruct",
          note="رصيد مجاني محدود — مش متأكد من حده"),
    Entry("ollama-local", "Ollama محلي", FREE_KEYLESS, needs_key=False, verified=False,
          base_url="http://127.0.0.1:11434/v1", model="llama3.2",
          note="مجاني تمامًا بس محتاج موديل متحمّل على السيرفر — مش متحمّل هنا"),
    Entry("custom", "مزوّد مخصص (من الإعدادات)", FREE_TIER, needs_key=True, verified=False,
          env="KEMET_LLM_API_KEY", base_url="", model="",
          note="الرابط والموديل اللي بيتحفظوا في شاشة الإعدادات"),
]
for entry in ENTRIES:
    if entry.build is None and entry.base_url:
        entry.build = _openai_compatible(entry)


# الأساسي اللي المستخدم اختاره من الشاشة (في الذاكرة، بيرجع لأول السجل لو
# السيرفر قام من جديد). مش بنحفظه في قاعدة البيانات عشان مفيش جدول إعدادات
# للمزوّدين — وده مكتوب صريح في شاشة الإعدادات.
_PREFERRED: str = ""


def set_preferred(key: str) -> bool:
    """يخلّي مزوّد معيّن أول واحد. بيرجّع False لو المفتاح مش في السجل."""
    global _PREFERRED
    if key and not any(entry.key == key for entry in ENTRIES):
        return False
    _PREFERRED = key or ""
    return True


def preferred() -> str:
    return _PREFERRED


def ordered() -> list[Entry]:
    """الترتيب: اللي المستخدم اختاره، وبعده اللي عنده مفتاح، وبعده بلا مفتاح.

    المزوّد بلا مفتاح (Pollinations) بيرد على طلب واحد في المرة وبياخد ١٥–٢٠
    ثانية للجواب العربي، فمكانه **احتياطي** مش أساسي لما يبقى فيه مزوّد بمفتاح.
    واللي فشل ٣ مرات ورا بعض بيروح آخر القايمة.
    """
    def rank(entry: Entry):
        downgraded = 1 if entry.consecutive_fails >= 3 else 0
        return (0 if entry.key == _PREFERRED else 1,
                0 if entry.available else 1, downgraded,
                0 if entry.needs_key else 1,
                0 if entry.verified else 1,
                -entry.success_rate, entry.consecutive_fails)

    return sorted(ENTRIES, key=rank)


# مزوّدين برّه سلسلة الشات لسبب موثّق بالقياس. لسه مسجّلين في ENTRIES
# وقابلين للقياس بـ/brain-probe، عشان لما يتصلحوا نرجّعهم بكوميت واحد.
CHAIN_EXCLUDED: dict[str, str] = {
    "pollinations": (
        "١٩ ديسمبر ٢٠٢٦ ٠٠:٢٠ — واجهة OpenAI-compatible بتاعتهم بترفض كل موديل: "
        "«Invalid model or alias: openai/gpt-6-luna:classic» (HTTP 400 في ٠.٦–٢.١ "
        "ثانية) مع openai-fast وgpt-oss-20b وgpt-oss. الـ/models بتعلن موديل "
        "واحد بس (openai-fast)، ونقطة /openai الأصلية بترد ٢٠٠ في ٠.٣ ثانية، "
        "يعني العيب في الـalias عندهم مش في الشبكة. وصفر من ١٠٧٤ سؤال في "
        "الحملة اتجاوب من pollinations. الرجوع بكوميت واحد لما يتصلح."
    ),
}


def usable() -> list[Entry]:
    """اللي ينفع نبعتله طلب دلوقتي فعلًا.

    المزوّد اللي مش محتاج مفتاح ومش متحقق (زي ollama المحلي) مابيتبعتلوش طلب
    افتراضيًا: بنجرّب المتحقق بس، عشان مانضيّعش وقت المستخدم على محاولة
    فاشلة معروفة.
    """
    # مزوّد رفض بـ429 أو 401/402/403 لسه قريب بيتشال من السلسلة شوية، بدل ما
    # كل سؤال يدفع تمن محاولة فاشلة ويعيد التسليم لنفس اللي بعده.
    # (١٨ ديسمبر ٢٠٢٦ — سؤال واحد كان بياخد ٢٤ ثانية بسبب 429 متكرر من جيميناي.)
    cutoff = time.time() - BLOCK_BACKOFF_SECONDS
    now = time.time()
    return [entry for entry in ordered()
            if entry.key not in CHAIN_EXCLUDED
            and entry.available and (entry.verified or entry.needs_key)
            and float(getattr(entry, "blocked_until", 0.0) or 0.0) <= now
            and float(getattr(entry, "last_block_at", 0.0) or 0.0) < cutoff]


def block_for_the_day(key: str, reason: str) -> float:
    """يقفل مزوّد قال إن مخصصه اليومي خلص، لحد منتصف الليل UTC.

    الرقم اللي بيتحفظ هو العدّاد الحقيقي (`used`) — مش بنزوّر السقف عشان
    يبان مقفول. القفل ده حالة تشغيل: عملية جديدة بتحاول مرة واحدة،
    المزوّد بيرفض، والقفل بيرجع. (١٩ ديسمبر ٢٠٢٦)
    """
    now = time.time()
    midnight = (int(now) // 86400 + 1) * 86400
    for entry in ENTRIES:
        if entry.key == key:
            entry.blocked_until = float(midnight)
            entry.blocked_reason = str(reason or "")[:160]
            return entry.blocked_until
    return 0.0


LAST_ERRORS: dict[str, str] = {}


# آخر مزوّد رد فعلًا. الحملة بتقراه بعد كل سؤال عشان كل رقم يبقى منسوب
# لموديل معيّن، بدل ما «ناجح» تتحسب على السلسلة كلها.
# (١٨ ديسمبر ٢٠٢٦)
# الموديلات اللي ردّت فعلًا على سؤال حقيقي بالعربي، مقاسة بالثانية.
# مش أسماء في config: كل واحد فيهم اتبعتله سؤال ورد. (١٨ ديسمبر ٢٠٢٦)
VERIFIED_MODELS: list[dict[str, object]] = [
    {"provider": "kilo", "model": "upstage/solar-mini-4-5-free", "seconds": 1.2},
    {"provider": "kilo", "model": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free", "seconds": 1.5},
    {"provider": "kilo", "model": "openrouter/free", "seconds": 1.8},
    {"provider": "kilo", "model": "nvidia/nemotron-3.5-lightning:free", "seconds": 11.8},
    {"provider": "horde", "model": "koboldcpp/Apertus-v1.5-8B", "seconds": 3.8},
    {"provider": "horde", "model": "koboldcpp/Rocinante-X-12B", "seconds": 3.0},
    {"provider": "horde", "model": "koboldcpp/L3-8B-Stheno-v3.2", "seconds": 7.2},
    {"provider": "horde", "model": "koboldcpp/Llama-3.2-3B-Instruct", "seconds": 9.6},
    {"provider": "gemini", "model": "gemini-3.5-flash", "seconds": 4.0},
    {"provider": "gemini", "model": "gemini-3.5-flash-lite", "seconds": 5.0},
]


# مسار الدراسة: موديلات جاوبت إعراب وصرف صح على أسئلة قابلة للفحص.
# «نجح الطالبُ» اتعرّبت فاعل عندهم، مش مبتدأ. الباقي بيتكلم عادي بس مايشرحش
# له نحوه. (١٨ ديسمبر ٢٠٢٦ — القرار ده من قياس، مش من رأي.)
STUDY_LANE: list[dict[str, object]] = [
    # ٣ من ٣ صح بنفس الصياغة: «فاعل مرفوع وعلامة رفعه الضمة». (١٨ ديسمبر ٢٠٢٦)
    {"provider": "gemini", "model": "gemini-3.5-flash-lite",
     "passed": ["i3rab_fail"] * 3},
    # بديل بطيء بس صح ٣ من ٣ (١٦–٢٣ ثانية). بيتسأل بس لو الأول وقف.
    # (١٨ ديسمبر ٢٠٢٦)
    {"provider": "kilo", "model": "nvidia/nemotron-3.5-lightning:free",
     "passed": ["i3rab_fail"] * 3},
    # اتشالوا بعد تكرار السؤال: nemotron-nano ٢/٣ وقال «مفعول به»،
    # openrouter/free ٢/٣، وhorde Apertus ١/٣ وRocinante ١/٣
    # وL3-8B-Stheno ٠/٢ («مبنية على الفتح»)، وLlama-3.2-3B ١/٢.
    # سؤال واحد كان بيأهّلهم، وده كان هيخلي KEMET يشرح له إعراب غلط.
]


def study_lane_models() -> list[str]:
    """The models allowed to answer a study question, by name."""
    return [str(row["model"]) for row in STUDY_LANE]


def study_attempts() -> list[tuple[Any, str]]:
    """(entry, model) pairs the study lane may try, in measured order.

    The lane models are named models on providers, not the provider's default,
    so each attempt carries both. A provider that is not usable right now is
    dropped here rather than failing later.
    """
    usable = {entry.key: entry for entry in usable_entries()}
    out: list[tuple[Any, str]] = []
    for row in STUDY_LANE:
        entry = usable.get(str(row["provider"]))
        if entry is None:
            continue
        out.append((entry, str(row["model"])))
    return out


def usable_entries() -> list[Entry]:
    """The entries that can be sent to right now."""
    return usable()


def may_answer_study(model: str) -> bool:
    """Only a model that passed the grammar check may explain his syllabus."""
    return str(model or "") in set(study_lane_models())


def verified_models() -> list[dict[str, object]]:
    """The models that answered a real question, fastest first."""
    return sorted(
        (dict(row) for row in VERIFIED_MODELS),
        key=lambda row: float(row.get("seconds") or 0.0),
    )


BLOCK_BACKOFF_SECONDS = 120.0

LAST_OK: dict[str, object] = {"provider": "", "model": "", "at": 0.0}


def note_ok(key: str, model: str = "") -> None:
    LAST_OK["provider"] = str(key or "")
    LAST_OK["model"] = str(model or "")
    LAST_OK["at"] = time.time()


def note_error(key: str, message: str) -> None:
    """آخر رسالة فشل لكل مزوّد — تبان في /health بدل ما نلزق اللوج."""
    LAST_ERRORS[str(key)] = str(message or "")[:160]


def record(key: str, ok: bool, status: int | None = None) -> None:
    for entry in ENTRIES:
        if entry.key != key:
            continue
        if ok:
            entry.ok += 1
            entry.consecutive_fails = 0
        else:
            entry.fail += 1
            entry.consecutive_fails += 1
            if status in (401, 402, 403, 429):
                entry.last_block_at = time.time()
        return


def credential_for(account) -> str:
    """حساب اختبار ولا إنتاج؟ من `KEMET_TEST_ACCOUNTS` (إيميلات مفصولة بفاصلة)."""
    raw = os.environ.get("KEMET_TEST_ACCOUNTS", "")
    allowed = {item.strip().lower() for item in raw.split(",") if item.strip()}
    email = str(getattr(account, "email", account) or "").strip().lower()
    return "test" if email and email in allowed else "prod"


def build_model(entry: Entry, model: str, credential: str = "prod"):
    """مزوّد بموديل معيّن، مبني من الأول.

    ١٨ ديسمبر ٢٠٢٦: تعديل `client.model` بعد البناء مش بيغيّر الطلب لمزوّد
    بيحط اسم الموديل في الـURL (pollinations بعت الافتراضي ورد
    `Invalid model or alias`). فالموديل بيتحدد وقت البناء، والعميل بيتبني
    على الـbase_url المسجّل للمزوّد.
    """
    from app.brain.client import OpenAIChatClient

    model = str(model or "").strip()
    if not model:
        raise ValueError("مفيش موديل")
    if not str(getattr(entry, "base_url", "") or "").strip():
        raise RuntimeError(f"{entry.key}: مفيش base_url، مش هينفع موديل بالاسم")
    key = entry.key_value(credential)
    return OpenAIChatClient(base_url=entry.base_url, api_key=key, model=model)


def build(entry: Entry, credential: str = "prod"):
    if entry.build is None:
        raise RuntimeError(f"{entry.key} مش جاهز")
    key = entry.key_value(credential)
    if credential == "test" and entry.needs_key and not key:
        raise RuntimeError(f"{entry.key}: مفيش مفتاح اختبار ({entry.env}_TEST)")
    return entry.build(key)


def table() -> list[dict]:
    """جدول الشاشة: كل مزوّد بحالته، والأساسي هو اللي الطلب بيروحله الأول."""
    chain = usable()
    primary_key = chain[0].key if chain else ""
    rows = []
    for position, entry in enumerate(ordered(), start=1):
        rows.append({
            "rank": position, "key": entry.key, "label": entry.label,
            "free_how": entry.free_how, "needs_key": entry.needs_key,
            "verified": entry.verified, "available": entry.available,
            "ok": entry.ok, "fail": entry.fail, "note": entry.note,
            "base_url": entry.base_url, "model": entry.model,
            "primary": entry.key == primary_key,
            "last_error": LAST_ERRORS.get(entry.key, ""),
            "status": ("شغال" if entry.key == primary_key
                       else "جاهز" if entry.available and entry.key in
                       {item.key for item in chain}
                       else "محتاج مفتاح" if entry.needs_key and not entry.available
                       else "احتياطي"),
        })
    return rows
