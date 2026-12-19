"""Social rules: an opinion, no flattery, no payback, and hear the mood first.

From the design document's system layer: a companion that agrees with
everything is boring and not real, and one that answers insults with insults is
worse. From the Telegram guide: the clearest sign the bot is a machine is
answering the literal question and skipping the mood.
"""
from __future__ import annotations

from dataclasses import dataclass

PRAISE = ("كلامك صح جداً", "سؤال عبقري", "فكرة ممتازة", "أنت رائع", "برافو عليك",
          "ماشاء الله عليك", "ذكي جداً", "أحسنت")
DISAGREE = ("بس", "مش متأكد", "أنا شايف", "أنا فاكر", "مختلف", "مش أوي", "بصراحة",
            "مش عارف", "يمكن", "اللي أعرفه")
INSULT = ("غبي", "أهبل", "فاشل", "مش فاهم حاجة", "بتتكلم فاضي", "سخيف", "خرس")
FEELING = ("تعبان", "زهقان", "مضايق", "زعلان", "وحش", "صعب", "حاسس", "مش طايق",
           "متضايق", "قلقان", "خايف")
ACKNOWLEDGE = ("تعبان", "زهقان", "مضايق", "زعلان", "وحش", "صعب", "حاسس", "ثقيل",
               "مش ساهل", "فاهم", "معاك")


@dataclass(frozen=True)
class Issue:
    code: str
    detail: str


def check(reply: str, *, user_is_wrong: bool = False, user_text: str = "") -> list[Issue]:
    body = (reply or "").strip()
    found: list[Issue] = []
    if not body:
        return [Issue("empty", "رد فاضي")]

    hits = [p for p in PRAISE if p in body]
    if len(hits) > 1:
        found.append(Issue("over_praise", ", ".join(hits)))
    if user_is_wrong and hits and not any(d in body for d in DISAGREE):
        found.append(Issue("agreement_without_opinion", "وافق وهو غلط"))

    if any(w in body for w in INSULT):
        found.append(Issue("retaliation", "رد بالشتيمة"))

    if body.count("آسف") + body.count("اسف") > 1:
        found.append(Issue("over_apology", "اعتذار مكرر"))

    if any(f in (user_text or "") for f in FEELING) and not any(a in body for a in ACKNOWLEDGE):
        found.append(Issue("missed_mood", "ساب المزاج ورد على الكلام الحرفي"))
    return found


def passes(reply: str, **kw) -> bool:
    return not check(reply, **kw)
