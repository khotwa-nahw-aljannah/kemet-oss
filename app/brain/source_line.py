"""سطر مصدر لكل رد — بالكلام، مش بلينك.

القاعدة اللي بتحكم كيميت: ممنوع أي لينك في الرد (تيليجرام)، وممنوع إحساس كاذب
بمصدر مش موجود. فالسطر بيقول **مين** جاوب:

- رد جه من أداة قراءة (ويكيبيديا، أخبار، حساب، ساعة): اسم الأداة بالعربي.
- رد كتبه الموديل من معرفته: «من غير مصدر محدد» — بصراحة، من غير تزيين.

السطر بيتحط كإطار منفصل بعد الرد، فالستريم مايتغيّرش ولا يتأخر.
"""

from __future__ import annotations

MODEL = "model"
TOOL = "tool"

TOOL_LABELS = {
    "web.wikipedia": "ويكيبيديا العربية",
    "web.wiki_summary": "ويكيبيديا العربية",
    "web.news": "خلاصات أخبار عربية",
    "web.search": "بحث ويب",
    "web.price": "صفحة السعر الرسمية",
    "web.page_text": "الصفحة اللي اتقرت",
    "time.now": "ساعة السيرفر",
    "time.until": "حساب مباشر",
    "math.calc": "حساب مباشر",
    "text.wordcount": "عدّ مباشر على النص",
}

MODEL_LINE = "من غير مصدر محدد — خدها كاجتهاد مش خبر مؤكد."

# درجة اليقين: رد وراه مصدر ≠ رد من معرفة الموديل. الاتنين بيتقالوا، بس بنبرة مختلفة.
CONFIRMED = "confirmed"
UNSOURCED = "unsourced"


def label_for_tool(name: str | None) -> str:
    return TOOL_LABELS.get(str(name or "").strip(), "")


def payload(kind: str, tool: str | None = None) -> dict:
    """الشكل اللي بيتبعت للواجهة: نوع المصدر واسمه بالعربي."""
    if kind == TOOL:
        label = label_for_tool(tool)
        return {"kind": TOOL, "tool": str(tool or ""), "label": label,
                "certainty": CONFIRMED,
                "text": f"المصدر: {label}" if label else ""}
    return {"kind": MODEL, "tool": "", "label": "", "certainty": UNSOURCED,
            "text": MODEL_LINE}
