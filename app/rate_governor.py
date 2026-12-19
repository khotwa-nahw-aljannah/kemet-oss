"""حاكم المعدّل: بكتين لكل (مزوّد، موديل) — طلبات في الدقيقة وتوكنز في الدقيقة.

المشكلة: السقف اليومي لوحده مابيمنعش 429. المزوّد بيرفض لما تعدّي RPM أو TPM
في الدقيقة، فالحيطة الحقيقية دقيقة مش يومية.

القاعدة هنا:
- بكت RPM وبكت TPM بيتعبّوا بالكامل كل دقيقة (مش تسريب تدريجي — دي أسهل للحساب
  وأقرب لسلوك المزوّد).
- طلب جديد **بيحجز** prompt_tokens + max_tokens مقدّمًا، ولما الرد يوصل بيرجّع
  الفرق (المدفوع الفعلي = اللي اتولد). من غير الحجز ده، الردود الطويلة بتعدّي TPM.
- semaphore صغير للتزامن لكل (مزوّد، موديل).
- السقف الفعلي اليومي = min(المعلن أو بروفايل متحفظ، الحاجز التشغيلي) — الحاجز
  سقف مش بديل.

كل حاجة في الذاكرة: الخدمة بتشتغل process واحد (زي ما الـDockerfile بيقول)،
والعدادات اليومية الحقيقية في جدول `kemet_provider_usage`.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

# بروفايل متحفظ للمزوّد اللي مابيعلنش أرقام: مش «حقيقة»، ده حاجز مسمّى.
CONSERVATIVE = {"rpm": 5, "tpm": 20000, "concurrency": 1, "rpd": 50}


@dataclass
class Bucket:
    """بكت بسيط بيتعبّى بالكامل كل فترة."""

    capacity: float
    period: float = 60.0
    tokens: float = field(default=0.0)
    updated: float = field(default=0.0)

    def _refill(self, now: float) -> None:
        if not self.updated:
            self.tokens = self.capacity
            self.updated = now
            return
        elapsed = now - self.updated
        if elapsed <= 0:
            return
        if elapsed >= self.period:
            self.tokens = self.capacity
        else:
            self.tokens = min(self.capacity, self.tokens + self.capacity * (elapsed / self.period))
        self.updated = now

    def take(self, amount: float, now: float | None = None) -> bool:
        moment = time.monotonic() if now is None else now
        self._refill(moment)
        if amount > self.capacity:
            return False
        if self.tokens < amount:
            return False
        self.tokens -= amount
        return True

    def give_back(self, amount: float) -> None:
        if amount <= 0:
            return
        self.tokens = min(self.capacity, self.tokens + amount)


@dataclass
class Ticket:
    provider: str
    model: str
    reserved: int
    granted: bool = False
    prompt: int = 0


class Governor:
    """بكتات وتزامن لكل (مزوّد، موديل)."""

    def __init__(self) -> None:
        self._requests: dict[tuple[str, str], Bucket] = {}
        self._tokens: dict[tuple[str, str], Bucket] = {}
        self._slots: dict[tuple[str, str], asyncio.Semaphore] = {}

    def _key(self, provider: str, model: str) -> tuple[str, str]:
        return (str(provider), str(model or ""))

    def reset(self) -> None:
        """تصفير كل البكتات — للاختبارات ولأي إعادة تحميل إعدادات."""
        self._requests.clear()
        self._tokens.clear()
        self._slots.clear()

    def profile(self, provider: str, model: str) -> dict:
        """حدود الدقيقة: من ملف الحدود لو معلنة، وإلا البروفايل المتحفظ."""
        from app import provider_limits

        declared = provider_limits.limit_for(provider, model)
        rpm = declared.get("rpm") or CONSERVATIVE["rpm"]
        tpm = declared.get("tpm") or CONSERVATIVE["tpm"]
        state = declared.get("state") or "unknown"
        concurrency = 2 if declared.get("rpm") else CONSERVATIVE["concurrency"]
        return {"rpm": int(rpm), "tpm": int(tpm), "concurrency": int(concurrency),
                "state": state}

    def _buckets(self, provider: str, model: str) -> tuple[Bucket, Bucket]:
        key = self._key(provider, model)
        profile = self.profile(provider, model)
        if key not in self._requests:
            self._requests[key] = Bucket(capacity=profile["rpm"])
            self._tokens[key] = Bucket(capacity=profile["tpm"])
        return self._requests[key], self._tokens[key]

    def slot(self, provider: str, model: str) -> asyncio.Semaphore:
        key = self._key(provider, model)
        if key not in self._slots:
            self._slots[key] = asyncio.Semaphore(self.profile(provider, model)["concurrency"])
        return self._slots[key]

    def try_acquire(self, provider: str, model: str, prompt_tokens: int,
                    max_output: int = 512, now: float | None = None) -> Ticket:
        """محاولة حجز غير حاجزة: لو مفيش سعة دلوقتي، التذكرة بترجع مرفوضة."""
        requests, tokens = self._buckets(provider, model)
        reserve = max(1, int(prompt_tokens)) + max(0, int(max_output))
        if not requests.take(1, now):
            return Ticket(provider, model, reserve, granted=False)
        if not tokens.take(reserve, now):
            requests.give_back(1)
            return Ticket(provider, model, reserve, granted=False, prompt=int(prompt_tokens))
        return Ticket(provider, model, reserve, granted=True, prompt=int(prompt_tokens))

    def settle(self, ticket: Ticket, actual_output_tokens: int = 0) -> None:
        """يرجّع الفرق بين المحجوز والفعلي (أو يخصم الزيادة لو الرد أطول)."""
        if not ticket.granted:
            return
        _, tokens = self._buckets(ticket.provider, ticket.model)
        used = max(0, int(actual_output_tokens))
        # اللي اتحجز فعليًا هو prompt + max_output، والـprompt اتدفع خلاص.
        reserved_output = ticket.reserved - ticket.prompt
        refund = reserved_output - used
        if refund > 0:
            tokens.give_back(refund)
        elif refund < 0:
            tokens.take(-refund)


_GOVERNOR = Governor()


def governor() -> Governor:
    return _GOVERNOR


def estimate_tokens(text: str | None) -> int:
    """تقدير تقريبي زي ميزانية الرموز: حرف لكل ~٣ حروف."""
    body = str(text or "")
    return (len(body) + 2) // 3 if body else 0


def prompt_tokens(messages: list[dict]) -> int:
    return sum(estimate_tokens(item.get("text")) for item in messages if isinstance(item, dict))
