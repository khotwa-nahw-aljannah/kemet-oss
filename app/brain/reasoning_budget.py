"""ميزانية الاستدلال وكلفة إعادة التفكير (حصاد ChatGPT #2607 + #2605).

المشكلة: سلسلة التفكير والمراجعة تقدر تستهلك طلبات وحصة على سؤال بسيط، ومن
غير سقف واضح مفيش طريقة نعرف إننا عدّينا. الحل: ميزانية لكل دور بسقوف معلنة،
وكلفة مسجّلة لكل خطوة، ولما الميزانية تخلص بنقولها صريح بدل ما نتظاهر بالمراجعة.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# سقوف الدور: عدد الفحوصات، ومرور تحقق تاني، ونداءات أدوات
DEFAULT_CHECKS = 3
DEFAULT_PASSES = 1
DEFAULT_TOOL_CALLS = 8

# ترتيب الأولوية لو الميزانية أقل من عدد الملاحظات
# اللي بيغيّر الحكم بيتعرض للطالب (بالأولوية)، واللي مالوش علاقة بالحكم بيتسجل بس.
PRIORITY = ("consistency", "chem", "domain", "irab", "transition", "counterexample",
            "edge", "graph")
HIDDEN = ("loop",)
MAX_VISIBLE = 2


class BudgetError(ValueError):
    """طلب بره الميزانية."""


@dataclass
class TurnBudget:
    """ميزانية دور واحد: بتتصرف وبتتسجل، ومابترجعش تتعمر في نفس الدور."""

    max_checks: int = DEFAULT_CHECKS
    max_passes: int = DEFAULT_PASSES
    max_tool_calls: int = DEFAULT_TOOL_CALLS
    spent: dict = field(default_factory=dict)

    def _used(self, kind: str) -> int:
        return int(self.spent.get(kind, 0))

    def _limit(self, kind: str) -> int:
        if kind == "check":
            return self.max_checks
        if kind == "pass":
            return self.max_passes
        if kind == "tool":
            return self.max_tool_calls
        raise BudgetError(f"بند ميزانية غير معروف: {kind}")

    def can(self, kind: str, cost: int = 1) -> bool:
        return self._used(kind) + int(cost) <= self._limit(kind)

    def spend(self, kind: str, cost: int = 1) -> bool:
        """بيصرف لو فيه ميزانية، وبيرجّع False لو خلصت (من غير استثناء)."""
        if not self.can(kind, cost):
            return False
        self.spent[kind] = self._used(kind) + int(cost)
        return True

    def remaining(self, kind: str) -> int:
        return max(0, self._limit(kind) - self._used(kind))

    def exhausted(self, kind: str) -> bool:
        return self.remaining(kind) <= 0

    def report(self) -> dict:
        return {"spent": dict(self.spent),
                "left": {"check": self.remaining("check"), "pass": self.remaining("pass"),
                         "tool": self.remaining("tool")},
                "limits": {"check": self.max_checks, "pass": self.max_passes,
                           "tool": self.max_tool_calls}}


def for_tier(tier: str = "") -> TurnBudget:
    """ميزانية حسب الطبقة: الطبقة العميقة بتاخد فحوصات أكتر، والباقي زي ما هو."""
    name = str(tier or "").strip().lower()
    if name == "deep":
        return TurnBudget(max_checks=6, max_passes=2)
    return TurnBudget()


def note_cost(notes: list[dict]) -> int:
    """كلفة الملاحظات = عددها (كل ملاحظة فحص اشتغل)."""
    return len(notes or [])


def visible(notes: list[dict]) -> tuple[list[dict], list[dict]]:
    """(اللي يتعرض للطالب، اللي يتسجل في /api/why بس).

    ملاحظة الدوران مابتعرضش للطالب — مش بتغيّر حكم، ومكانها السجل.
    """
    shown = [item for item in (notes or []) if item.get("kind") not in HIDDEN]
    hidden = [item for item in (notes or []) if item.get("kind") in HIDDEN]
    return shown, hidden


def pick(notes: list[dict], budget: TurnBudget) -> tuple[list[dict], int]:
    """بيختار الملاحظات اللي تطلع في حدود الميزانية، بالأولوية.

    بيرجّع (الملاحظات المختارة، عدد اللي اتشال بسبب الميزانية).
    """
    if not notes:
        return [], 0
    candidates, _hidden = visible(notes)
    ordered = sorted(candidates, key=lambda item: (PRIORITY.index(item.get("kind"))
                                                   if item.get("kind") in PRIORITY
                                                   else len(PRIORITY)))
    chosen: list[dict] = []
    for item in ordered:
        if len(chosen) >= MAX_VISIBLE:
            break
        if budget.spend("check"):
            chosen.append(item)
    dropped = len(ordered) - len(chosen)
    return chosen, dropped


def exhaustion_note(dropped: int) -> str:
    """سطر صريح لما الميزانية تقطع فحوصات — بدل السكوت."""
    if dropped <= 0:
        return ""
    return (f"فيه {dropped} فحص تاني مكانش معايا ميزانية أشغّله في الدور ده — "
            f"اللي فوق متحقق منه باللي اشتغل بس.")


def should_call_second(*, failed_checks: int = 0, budget: "TurnBudget | None" = None,
                       trivial: bool = False) -> dict:
    """موازن الاستدعاء الثاني (حصاد ChatGPT #2606).

    نداء تاني (مزوّد تاني) مش مجاني، فمش بنعمله إلا لو فحص حتمي فشل فعلًا،
    وفيه ميزانية، والسؤال مش بسيط. غير كده الرد الأول كفاية.
    """
    budget = budget or TurnBudget()
    if trivial:
        return {"call": False, "reason": "سؤال بسيط مش محتاج نداء تاني"}
    if int(failed_checks or 0) <= 0:
        return {"call": False, "reason": "مفيش فحص حتمي فشل — الرد الأول كفاية"}
    if not budget.can("pass"):
        return {"call": False, "reason": "ميزانية مرور التحقق خلصت"}
    return {"call": True, "reason": f"{failed_checks} فحص فشل وفيه ميزانية مراجعة"}


def is_trivial(question: str) -> bool:
    """سؤال بسيط: قصير ومفيهوش علامات طلب مراجعة."""
    body = str(question or "").strip()
    return len(body) <= 20 and not any(word in body for word in ("أثبت", "اثبت", "ليه"))
