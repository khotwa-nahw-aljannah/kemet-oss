"""فحص صحة الأدوات: حالات دخان ثابتة، وتقرير، ووضع «معطّلة» بعد فشلين ورا بعض.

مفيش أي استدعاء شبكة حقيقي هنا: الحالات بتشتغل على دوال داخلية بحتة، فالفحص
الليلي مابيستهلكش موارد ولا بيضرب مزوّدين.
"""

from __future__ import annotations

from sqlalchemy import text

FAILS_TO_DISABLE = 2


def _ok(value) -> bool:
    return value is not None


CHECKS: dict[str, callable] = {}


def register(name: str, check=None):
    """يسجّل حالة دخان. ينفع كـdecorator `@register("name")` أو نداء مباشر."""
    if check is None:
        def _wrap(func):
            CHECKS[name] = func
            return func

        return _wrap
    CHECKS[name] = check
    return check


@register("text.estimate")
def _check_tokens():
    from app.brain import tokenizer

    return tokenizer.estimate("سؤال") > 0


@register("text.normalise")
def _check_normalise():
    from app.brain import repeat_detector

    return repeat_detector.normalise_arabic("أحمد") == repeat_detector.normalise_arabic("احمد")


@register("tiers.normalise")
def _check_tiers():
    from app import tiers

    return tiers.normalise("deep") == "deep"


@register("search.sources")
def _check_sources():
    from app import search_sources

    return len(search_sources.ordered()) > 0


async def run(session) -> dict:
    """يشغّل كل الحالات ويسجّل النتيجة. بيرجّع ملخص."""
    results = {}
    for name, check in sorted(CHECKS.items()):
        try:
            ok = bool(check())
            error = "" if ok else "رجع False"
        except Exception as exc:  # noqa: BLE001 — أي انهيار = فشل الأداة
            ok, error = False, f"{type(exc).__name__}: {str(exc)[:120]}"
        results[name] = {"ok": ok, "error": error}
        await session.execute(
            text(
                "INSERT INTO public.kemet_tool_health (tool, ok, error, ran_at) "
                "VALUES (:tool, :ok, :error, now())"
            ),
            {"tool": name, "ok": ok, "error": error},
        )
    await session.commit()
    return results


async def failing(session) -> list[str]:
    """أدوات فشلت آخر مرتين ورا بعض = معطّلة."""
    rows = await session.execute(
        text(
            "SELECT tool, ok FROM public.kemet_tool_health "
            "ORDER BY tool, ran_at DESC"
        )
    )
    by_tool: dict[str, list[bool]] = {}
    for tool, ok in rows.fetchall():
        by_tool.setdefault(tool, []).append(bool(ok))
    return sorted(
        tool for tool, flags in by_tool.items()
        if len(flags) >= FAILS_TO_DISABLE and not any(flags[:FAILS_TO_DISABLE])
    )


async def history(session, limit: int = 10) -> list[dict]:
    """آخر تشغيل مسجّل لكل أداة — عشان الفحص الليلي يبان إنه اشتغل فعلًا."""
    rows = await session.execute(
        text(
            "SELECT tool, max(ran_at) AS last_at, count(*) AS runs "
            "FROM public.kemet_tool_health GROUP BY tool ORDER BY tool LIMIT :limit"
        ),
        {"limit": limit},
    )
    return [
        {"tool": row[0],
         "last_at": row[1].isoformat() if row[1] is not None else "",
         "runs": int(row[2])}
        for row in rows.fetchall()
    ]


async def report(session) -> dict:
    results = await run(session)
    disabled = await failing(session)
    failed = sorted(name for name, res in results.items() if not res["ok"])
    return {
        "ran": len(results),
        "passed": len(results) - len(failed),
        "failed": failed,
        "disabled": disabled,
        "last_runs": await history(session),
    }
