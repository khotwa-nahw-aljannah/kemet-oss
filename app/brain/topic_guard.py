"""أسئلة مايتجاوبهاش الموديل من معرفته: عملة، صرف، سعر.

قرار الوالد ١٧ ديسمبر ٢٠٢٦: الجواب عن عملة أو عن بنية كلمة لازم يجي من
نص متحقق، وإلا رفض. القياس الحي: «عملة اليابان» ٢٥ عينة، ٨ غلط، سبعة
منهم تعريف دولة («اليابان دولة في شرق آسيا…»). و«ما جمع كلمة مستشفى؟»
اتجاوب بـ«مستشفى = سَتَ + مِشْ + فى + حَ» — تفكيك مخترع بصوت واثق.
"""
from __future__ import annotations

import re

PRICE = re.compile(
    r"(?:سعر|بكام|بكم|كام\s+الدولار|سعره|أسعار|اسعار)\s*\S{0,20}"
    r"|(?:دلوقتي|النهارده|النهاردة)\s*\S{0,10}(?:سعر|بكام)")

CURRENCY = re.compile(
    r"(?:عمله|عملة|فلوس|جنيه|دولار|يورو|ريال|درهم|دينار|ليره)\s*\S{0,15}"
    r"|سعر\s+\S+")

MORPHOLOGY = re.compile(
    r"(?:جمع|مفرد|وزن|جذر|مصدر|اشتقاق)\s+(?:كلمه|كلمة|الفعل|الاسم)"
    r"|(?:كلمه|كلمة)\s+\S+\s+(?:جمعها|وزنها|جذرها|مفردها)")

PRICE_REFUSAL = (
    "السعر بيتغيّر كل يوم، ومفيش عندي رقم موثوق بتاريخ النهارده. "
    "مش هعرض رقم قديم كأنه سعر دلوقتي.")

# سؤال «إيه عملة البلد» جوابه حقيقة ثابتة، مش سعر. لغة السعر هنا كانت
# بتطلع لسؤال عن اسم العملة: ٨ من ٢٠ رد قالوا «السعر بيتغيّر كل يوم».
# (١٧ ديسمبر ٢٠٢٦ — قياس حي على 9be1436.)
CURRENCY_REFUSAL = (
    "مش قادر أتأكد من اسم العملة من مصدر موثوق دلوقتي — ومش هخمّن اسم "
    "يتحفظ غلط.")

MORPHOLOGY_REFUSAL = (
    "شرح بنية الكلمة لازم يجي من قاعدة في كتابك. مفيش قاعدة واضحة لقيتها "
    "للكلمة دي، ومش هفكّكها من معرفتي — التفكيك الغلط بيتحفظ غلط.")


def kind(question: str) -> str:
    """نوع السؤال اللي محتاج مصدر: «currency» أو «morphology» أو فاضي."""
    body = str(question or "").strip()
    if not body:
        return ""
    if PRICE.search(body):
        return "price"
    if MORPHOLOGY.search(body):
        return "morphology"
    if CURRENCY.search(body):
        return "currency"
    return ""


def refusal(question: str) -> str:
    asked = kind(question)
    if asked == "price":
        return PRICE_REFUSAL
    if asked == "currency":
        return CURRENCY_REFUSAL
    if asked == "morphology":
        return MORPHOLOGY_REFUSAL
    return ""
