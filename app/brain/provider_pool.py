"""مجمّع المزوّدين المجانيين: اختيار، تحويل عند الفشل، وطابور بدل الرفض.

العقد (لأي مستهلك: مسار الشات، `web_search.py`، أي أداة):

    from app.brain.provider_pool import get_pool, PoolExhausted, EXHAUSTED_LINE

    pool = get_pool()
    try:
        lease = await pool.lease(need="chat", prompt_tokens=1200, timeout_seconds=45)
    except PoolExhausted:
        # مفيش سعة دلوقتي بعد ما استنينا. اعرض EXHAUSTED_LINE وقف.
        ...
    try:
        async for piece in lease.provider.stream(turns):
            ...
        await lease.done(ok=True, output_tokens=n)
    except Exception:
        await lease.done(ok=False)
        raise

قواعد الاختيار (بالترتيب):
١. القدرة: `need` لازم يكون في `entry.capabilities` (افتراضي: chat لكل مزوّد).
٢. الحصة اليومية: المزوّد اللي عدّاده وصل سقفه بيتشال (نفس `provider_quota`).
٣. القاطع: المزوّد المقفول (٤٢٩ متكرر) بيتشال لحد ما نافذة القفل تخلص.
٤. التزامن/المعدّل: بندخل طابور على بكت الدقيقة بدل ما نرفض فورًا؛ أطول
   انتظار = `timeout_seconds`.
٥. الترتيب: ترتيب الدرجة (`tiers.chain`) — الأولوية للجاهز والمتحقق.

الاستنفاد: `PoolExhausted` بس، ومعاها `EXHAUSTED_LINE` — سطر عربي واحد
يقول الحقيقة للطالب. ممنوع أي رد إنجليزي أو تعليق مفتوح.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

EXHAUSTED_LINE = ("كيميت مش قادر يرد دلوقتي — السعة المجانية كلها مستعملة. "
                  "جرّب بعد شوية، وهتلاقي إجابة.")

# أطول انتظار افتراضي في الطابور قبل ما نقول «مفيش سعة».
DEFAULT_WAIT_SECONDS = 45.0
# أقل مسافة بين محاولتين على نفس المزوّد وهو مشغول.
_POLL_SECONDS = 0.5


class PoolExhausted(RuntimeError):
    """كل المزوّدين مستنفدين/مقفولين بعد انتظار."""

    def __init__(self, waited: float = 0.0, tried: list[str] | None = None):
        super().__init__(EXHAUSTED_LINE)
        self.waited = float(waited)
        self.tried = list(tried or [])


@dataclass
class ProviderLease:
    """مزوّد محجوز لدور واحد. لازم `done()` تتنادى في كل المسارات."""

    entry: Any
    provider: Any
    pool: "ProviderPool"
    started_at: float = field(default_factory=time.monotonic)
    settled: bool = False

    @property
    def key(self) -> str:
        return str(getattr(self.entry, "key", ""))

    async def done(self, ok: bool, output_tokens: int = 0) -> None:
        if self.settled:
            return
        self.settled = True
        await self.pool._settle(self, ok=ok, output_tokens=output_tokens)


class ProviderPool:
    """مجمّع رفيع فوق `tiers` + `provider_quota` + `circuit_breaker` + `rate_governor`."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    # ---------------------------------------------------------------- اختيار
    async def _candidates(self, session, need: str, tier: str) -> list:
        from app import circuit_breaker, model_registry, provider_quota, tiers

        chain = tiers.chain(tier)
        if not chain:
            return []
        if session is not None:
            chain = await provider_quota.filter_chain(session, chain)
        ready = []
        for entry in chain:
            caps = getattr(entry, "capabilities", None) or ("chat",)
            if need and need not in caps:
                continue
            if circuit_breaker.is_open(entry.key, getattr(entry, "model", "")):
                continue
            ready.append(entry)
        # المتحقق أولًا، وبعده الترتيب الأصلي للدرجة (مستقر).
        return sorted(ready, key=lambda e: 0 if getattr(e, "verified", False) else 1)

    async def lease(self, *, need: str = "chat", prompt_tokens: int = 0,
                    session=None, tier: str = "standard",
                    timeout_seconds: float = DEFAULT_WAIT_SECONDS) -> ProviderLease:
        """أول مزوّد متاح، مع طابور لحد `timeout_seconds`."""
        from app import model_registry, rate_governor

        started = time.monotonic()
        deadline = started + max(0.0, float(timeout_seconds))
        governor = rate_governor.governor()
        tried: list[str] = []
        while True:
            candidates = await self._candidates(session, need, tier)
            if not candidates:
                raise PoolExhausted(time.monotonic() - started, tried)
            for entry in candidates:
                tried.append(entry.key)
                ticket = governor.try_acquire(
                    entry.key, getattr(entry, "model", ""), prompt_tokens)
                if ticket is None or not getattr(ticket, "granted", False):
                    continue  # بكت الدقيقة ممتلئ: نشوف اللي بعده
                try:
                    provider = model_registry.build(entry)
                except Exception:  # noqa: BLE001 — مزوّد مش متظبّط: نعديه
                    continue
                if session is not None:
                    try:
                        from app import provider_quota

                        cap, source = provider_quota.cap_for(entry)
                        await provider_quota.consume(session, entry.key, source)
                    except Exception:  # noqa: BLE001 — العدّاد مايمنعش الدور
                        pass
                return ProviderLease(entry=entry, provider=provider, pool=self)
            if time.monotonic() >= deadline:
                raise PoolExhausted(time.monotonic() - started, tried)
            # طابور: نستنى شوية ونحاول تاني بدل ما نرفض الطالب.
            await asyncio.sleep(min(_POLL_SECONDS, max(0.0, deadline - time.monotonic())))

    # ---------------------------------------------------------------- تسوية
    async def _settle(self, lease: ProviderLease, *, ok: bool, output_tokens: int = 0) -> None:
        from app import circuit_breaker, model_registry

        try:
            model_registry.record(lease.key, ok)
        except Exception:  # noqa: BLE001
            pass
        if not ok:
            try:
                circuit_breaker.record(lease.key, getattr(lease.entry, "model", ""), 429)
            except Exception:  # noqa: BLE001
                pass


_POOL: ProviderPool | None = None


def get_pool() -> ProviderPool:
    global _POOL
    if _POOL is None:
        _POOL = ProviderPool()
    return _POOL
