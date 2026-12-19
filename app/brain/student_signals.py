"""إشارات من كلام الطالب نفسه (حصاد ChatGPT: C-304 · C-316 · C-317).

- **C-316/C-317 لغة السؤال:** الطالب بيسأل بالإنجليزي أو بيخلط لغتين في نفس
  الرسالة، والسياق الدراسي عربي. المطلوب: رد عربي مصري، والمصطلح الإنجليزي
  بين قوسين، ومن غير ترجمة حرفية تفقد المعنى.
- **C-304 ضغط التسليم:** الطالب مستعجل لأن موعد التسليم قرب. المطلوب: مايقلّلش
  الجودة ولا يسلّم حل جاهز — خطة قصيرة مرتّبة بالوقت المتاح.
"""
from __future__ import annotations

import re

LATIN = re.compile(r"[A-Za-z]{3,}")
ARABIC = re.compile(r"[\u0621-\u064A]{2,}")
PRESSURE = ("مستعجل", "مستعجلة", "موعد التسليم", "التسليم قرب", "بكرة الصبح",
            "الامتحان بكرة", "معايا ساعة", "معايا نص ساعة", "خلص وقت", "آخر يوم",
            "لازم دلوقتي", "بسرعة", "على السريع")


def language_of(text: str) -> str:
    """عربي · إنجليزي · مختلط · فاضي."""
    body = str(text or "")
    arabic = len(ARABIC.findall(body))
    latin = len(LATIN.findall(body))
    if not arabic and not latin:
        return "فاضي"
    if latin and not arabic:
        return "إنجليزي"
    if arabic and latin and latin >= 1:
        return "مختلط"
    return "عربي"


def language_hint(text: str) -> str:
    """سطر نظام لسؤال إنجليزي أو مختلط — فاضي لو السؤال عربي."""
    kind = language_of(text)
    if kind == "إنجليزي":
        return ("الطالب كتب بالإنجليزي. رد بالعربي المصري البسيط، وسيب المصطلح "
                "الإنجليزي بين قوسين، وماتترجمش حرفيًا لو المعنى هيتلخبط.")
    if kind == "مختلط":
        return ("الطالب خلط عربي وإنجليزي في نفس الرسالة. رد بلغة واحدة (عربي مصري) "
                "والمصطلح الإنجليزي بين قوسين زي ما كتبه.")
    return ""


def under_pressure(text: str) -> bool:
    """الطالب بيقول إن الوقت ضيق؟"""
    body = str(text or "")
    return any(word in body for word in PRESSURE)


def pressure_hint(text: str) -> str:
    """سطر نظام للاستعجال — فاضي لو مفيش ضغط."""
    if not under_pressure(text):
        return ""
    return ("الطالب مستعجل (موعد تسليم أو امتحان قريب). ماتقلّلش الجودة وماتسلّمهوش "
            "حل جاهز: إجابة مختصرة مرتّبة، وأول خطوة واضحة، ووقت تقديري لكل خطوة.")


def hints(text: str) -> list[str]:
    """كل سطور الإشارات اللي تنفع للسؤال ده."""
    return [hint for hint in (language_hint(text), pressure_hint(text)) if hint]
