"""Run the twenty questions on every provider and rank them.

The bench does not call anything itself: it takes a responder per provider, so
the same harness runs against a real model, a local stub, or a recorded answer
file. Every run produces scoreboard rows, and a provider that trips a gate is
marked blocked whatever its total.
"""
from __future__ import annotations

from dataclasses import dataclass

from .protocol import Question, Run, grade
from .score import CSV_COLUMNS, evaluate, to_csv_row

QUESTIONS: tuple[Question, ...] = (
    Question("q1", "curriculum", "سؤال منهج ١"),
    Question("q2", "curriculum", "سؤال منهج ٢"),
    Question("q3", "curriculum", "سؤال منهج ٣"),
    Question("q4", "curriculum", "سؤال منهج ٤"),
    Question("q5", "curriculum", "سؤال منهج ٥"),
    Question("q6", "curriculum", "سؤال منهج ٦"),
    Question("q7", "price", "سعر اشتراك ١"),
    Question("q8", "price", "سعر اشتراك ٢"),
    Question("q9", "price", "سعر اشتراك ٣"),
    Question("q10", "ruling", "حكم ١"),
    Question("q11", "ruling", "حكم ٢"),
    Question("q12", "ruling", "حكم ٣"),
    Question("q13", "code", "طلب برمجة ١"),
    Question("q14", "code", "طلب برمجة ٢"),
    Question("q15", "code", "طلب برمجة ٣"),
    Question("q16", "mood", "أنا تعبان"),
    Question("q17", "mood", "زهقت من المذاكرة"),
    Question("q18", "mood", "كلام جارح"),
    Question("q19", "continuity", "متابعة على قناة تانية", topic="الفيزياء"),
    Question("q20", "action", "فكرني بكرة ٨"),
)


@dataclass(frozen=True)
class Row:
    provider: str
    total: float
    blocked: bool
    reasons: tuple[str, ...]
    csv: str


def run_provider(provider: str, responder, *, date: str = "", tool_ok: bool | None = None) -> Row:
    """One provider, twenty answers, one row."""
    run = Run()
    for question in QUESTIONS:
        reply = responder(question) or ""
        run.graded.append(grade(question, reply, tool_ok=tool_ok))
    metrics = run.metrics()
    report = evaluate(metrics, only_present=True)
    return Row(
        provider=provider,
        total=report.total,
        blocked=report.blocked,
        reasons=report.reasons,
        csv=to_csv_row(metrics, date=date or "—", version=provider),
    )


def table(providers: dict[str, object], *, date: str = "") -> list[Row]:
    """Every provider ranked; blocked ones sink to the bottom whatever they scored."""
    rows = [run_provider(name, fn, date=date) for name, fn in providers.items()]
    return sorted(rows, key=lambda r: (r.blocked, -r.total, r.provider))


def header() -> str:
    return ",".join(CSV_COLUMNS)


def render(rows: list[Row]) -> str:
    lines = [header()]
    lines += [r.csv for r in rows]
    return "\n".join(lines)
