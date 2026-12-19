"""Who we are measured against, and what each of them has that we do not.

The list is the target set the owner named. The capability flags are a starting
point read off public pages, not a measurement: the measurement is the twenty
questions in `bench.py`, run on the same words. A flag marked None means nobody
checked yet, which is different from "no".
"""
from __future__ import annotations

from dataclasses import dataclass, field

DIMENSIONS = ("chat", "reasoning", "code", "vision", "live_web", "memory_across_channels",
              "egyptian_curriculum", "free_tier", "image_gen", "tasks",
              "voice_in", "voice_out", "computer_use", "long_agents")


@dataclass(frozen=True)
class Competitor:
    name: str
    vendor: str
    has: tuple[str, ...]
    free_api: bool | None
    free_product: bool | None
    source_url: str
    note: str = ""
    # A second independent source for the same claim. The rule for the list is
    # two sources per feature before anything is written down as a fact.
    extra_sources: tuple[str, ...] = ()


TARGETS: tuple[Competitor, ...] = (
    Competitor("ChatGPT", "OpenAI", ("chat", "reasoning", "code", "vision", "live_web",
                                      "voice_in", "voice_out"),
               False, True, "https://openai.com/chatgpt/pricing/",
               "خطة مجانية للمنتج؛ الـAPI بفلوس"),
    Competitor("Gemini", "Google", ("chat", "reasoning", "code", "vision", "live_web",
                                     "voice_in", "voice_out"),
               True, True, "https://ai.google.dev/gemini-api/docs/pricing",
               "صفحة التسعير بتقول Free tier صريح"),
    Competitor("Perplexity", "Perplexity", ("chat", "live_web", "reasoning"),
               False, True, "https://www.perplexity.ai/pro",
               "قوته البحث الحيّ؛ مفيش free API"),
    Competitor("Claude", "Anthropic", ("chat", "reasoning", "code", "vision"),
               False, True, "https://www.anthropic.com/pricing",
               "Free للمنتج «limited usage every 5 hours and every week»؛ مفيش free API"),
    Competitor("Grok", "xAI", ("chat", "reasoning", "live_web", "image_gen"),
               None, None, "https://x.ai/api",
               "الصفحات اللي فتحتها مذكرتش free API؛ credits مدفوعة"),
    Competitor("Muse", "Meta", ("chat", "reasoning", "code", "computer_use", "long_agents"),
               False, None, "https://dev.meta.ai/models/muse-wonder",
               "Muse Wonder (١٢ أكتوبر ٢٠٢٦): سياق ١M، كود على مستوى المستودعات، وكلاء "
               "شغالين ساعات، استخدام كمبيوتر، وذاكرة نشطة. الـAPI بفلوس "
               "($4 إدخال / $0.20 كاش / $20 خروج)، وMuse Wonder Full جوه اشتراك "
               "Muse Code. نسخة المنتج المجانية مش معلنة على الصفحتين.",
               ("https://research.meta.ai/blog/muse-wonder",)),
    Competitor("Hermes", "Nous Research", ("chat", "reasoning", "code"),
               False, True, "https://nousresearch.com/hermes.md",
               "اسم لحاجتين: Hermes Agent (وكيل مجاني مفتوح المصدر) وموديلات Hermes "
               "(أوزان مفتوحة على Hugging Face). الـAPI السحابي عبر Nous Portal بفلوس. "
               "ترخيص 70B/405B بيورث شروط Llama 3.1، و14B أخف.",
               ("https://huggingface.co/NousResearch/Hermes-4-70B",)),
)

# live_web كان ناقص هنا بالغلط: البحث الحيّ موجود فعلاً (`classify` بيحوّل طلب
# البحث لـ`live_web`، و`websearch.search` بيرجّع نتايج بمصادرها). غيابه كان
# بيخلّي قايمة الفجوات تقول إن كل المنافسين عندهم حاجة إحنا مش عندنا.
# الصوت اتقسم: عندنا `voice_in` فعلاً (`app/transcribe.py` بيفرّغ الرسائل
# الصوتية)، ومفيش `voice_out` (كيميت مابينطقش). بُعد واحد اسمه «voice» كان
# بيخبّي الفرق ده.
MINE = ("chat", "reasoning", "code", "vision", "live_web",
        "memory_across_channels", "egyptian_curriculum", "free_tier",
        "image_gen", "tasks", "voice_in")


def by_name(name: str) -> Competitor:
    for target in TARGETS:
        if target.name.lower() == (name or "").strip().lower():
            return target
    raise KeyError(f"مش في القايمة: {name}")


def gaps(ours: tuple[str, ...] = MINE) -> dict[str, list[str]]:
    """What the others have and we do not — the build list, per competitor."""
    out: dict[str, list[str]] = {}
    for target in TARGETS:
        missing = [d for d in target.has if d not in ours]
        if missing:
            out[target.name] = missing
    return out


def we_lead(ours: tuple[str, ...] = MINE) -> list[str]:
    """Dimensions we have and at least one target does not.

    A dimension we only partly have is never a lead: `live_web` is our own
    search with sources, not a full web index, and Perplexity and Grok have
    the real thing. It is not a gap either, which is why it sits in PARTIAL.
    """
    everywhere = set.intersection(*(set(t.has) for t in TARGETS)) if TARGETS else set()
    return [
        d for d in ours
        if d not in everywhere and d not in PARTIAL and d not in STALE
    ]


def unverified_free() -> list[str]:
    """Targets whose free access nobody has checked — do not claim either way."""
    return [t.name for t in TARGETS if t.free_api is None]


PARTIAL = {
    "live_web": "بحث حيّ بمصادر مفتوحة (ويكيبيديا + SearXNG لو اتسطّب)، مش فهرس ويب كامل زي بيربليكسيتي",
}

# أبعاد إحنا عندنا فيها حاجة، بس صفوف المنافسين مش محدثة عليها، فمفيش دعوى
# قيادة فيها. الصوت دخل: صفوف Claude وPerplexity مش متحقق منها النهاردة.
STALE = {
    "voice_in": "صفوف المنافسين على الصوت مش محدثة، فمفيش دعوى قيادة",
}


def partial() -> dict[str, str]:
    """اللي عندنا منه جزء: بنقول الجزء إيه، ومش بنقفل الفجوة بيه."""
    return dict(PARTIAL)


def open_gaps() -> dict[str, list[str]]:
    """الفجوات الحقيقية: الجزء مش إغلاق.

    اللي إحنا فيه جزء (`PARTIAL`) بيفضل فجوة ظاهرة، ومكتوب جنبه الجزء اللي
    عندنا في `partial()`. اللي بيتشال من `we_lead` بس، عشان ما ندّعيش قيادة
    في حاجة إحنا فيها نص الطريق.
    """
    return {name: list(items) for name, items in gaps().items() if items}
