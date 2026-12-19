"""Teaching rules for KEMET: hint ladder, weakness memory, exam mode, honesty.

All deterministic, standard library only. The point is that the rule lives in
code, not in a prompt a model may drift from.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --- 1. hint ladder ------------------------------------------------------
@dataclass
class HintLadder:
    """No full solution before two hints.

    ``hints`` are ordered from lightest to strongest; the solution is released
    only after the learner has asked for every hint.
    """

    hints: list[str]
    solution: str
    given: list[int] = field(default_factory=list)

    HINTS_REQUIRED = 2

    def ask(self, *, want_solution: bool = False) -> dict:
        if want_solution:
            if len(self.given) < min(self.HINTS_REQUIRED, len(self.hints)):
                return {
                    "kind": "refused",
                    "reply": "قبل الحل الكامل: قولّي وصلت لفين، وهات تلميحين الأول.",
                    "next": "hint",
                }
            return {"kind": "solution", "reply": self.solution}
        for index in range(len(self.hints)):
            if index not in self.given:
                self.given.append(index)
                return {"kind": "hint", "index": index + 1,
                        "reply": self.hints[index],
                        "remaining": len(self.hints) - len(self.given)}
        return {"kind": "solution", "reply": self.solution}


# --- 2. weakness memory --------------------------------------------------
class WeaknessTracker:
    """Remembers which topics a learner misses, so review targets them."""

    def __init__(self, path: str = ":memory:") -> None:
        self._db = sqlite3.connect(path)
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS misses (
                learner TEXT, subject TEXT, topic TEXT, at TEXT)"""
        )
        self._db.commit()

    def record(self, learner: str, subject: str, topic: str) -> None:
        if not (learner and subject and topic):
            raise ValueError("learner, subject and topic are all required")
        self._db.execute("INSERT INTO misses VALUES (?,?,?,?)", (learner, subject, topic, _now()))
        self._db.commit()

    def weak_topics(self, learner: str, *, limit: int = 5) -> list[tuple[str, str, int]]:
        rows = self._db.execute(
            """SELECT subject, topic, COUNT(*) n FROM misses WHERE learner=?
               GROUP BY subject, topic ORDER BY n DESC, topic LIMIT ?""",
            (learner, limit)).fetchall()
        return [(r[0], r[1], r[2]) for r in rows]

    def mastered(self, learner: str, subject: str, topic: str) -> None:
        self._db.execute("DELETE FROM misses WHERE learner=? AND subject=? AND topic=?",
                         (learner, subject, topic))
        self._db.commit()


# --- 3. exam mode --------------------------------------------------------
@dataclass(frozen=True)
class Question:
    id: str
    topic: str
    prompt: str
    answer: str
    difficulty: int  # 1 easy .. 3 hard


class Exam:
    """Picks graded questions and scores them, easiest first."""

    def __init__(self, bank: list[Question]) -> None:
        if not bank:
            raise ValueError("an exam needs at least one question")
        self.bank = sorted(bank, key=lambda q: (q.difficulty, q.id))
        self.answers: dict[str, str] = {}

    def next_question(self) -> Question | None:
        for q in self.bank:
            if q.id not in self.answers:
                return q
        return None

    def answer(self, question_id: str, answer: str) -> None:
        if not any(q.id == question_id for q in self.bank):
            raise KeyError(f"no question {question_id}")
        self.answers[question_id] = (answer or "").strip()

    def result(self) -> dict:
        right = [q for q in self.bank if self.answers.get(q.id, "").strip() == q.answer]
        wrong = [q for q in self.bank if q.id in self.answers and q.id not in {r.id for r in right}]
        return {
            "asked": len(self.answers),
            "total": len(self.bank),
            "right": len(right),
            "wrong": len(wrong),
            "wrong_topics": sorted({q.topic for q in wrong}),
            "finished": self.next_question() is None,
        }


# --- 4. honesty about sources -------------------------------------------
def with_source(answer: str, *, sources: list[str], threshold: int = 1) -> dict:
    """Label an answer as sourced or uncertain. Never silently confident."""
    answer = (answer or "").strip()
    if not answer:
        return {"reply": "مش عارف.", "confidence": "none", "sources": []}
    if len(sources) >= threshold:
        return {"reply": answer, "confidence": "sourced", "sources": sources}
    return {
        "reply": answer + "\n\n(مش متأكد: الإجابة دي مش من مستند أو مصدر عندي.)",
        "confidence": "unsourced",
        "sources": [],
    }


# --- 5. review cards -----------------------------------------------------
def flashcards_csv(cards: list[tuple[str, str]]) -> str:
    """Two-column CSV that Anki and similar free tools import directly."""
    import csv
    import io
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for front, back in cards:
        if not (front or "").strip() or not (back or "").strip():
            raise ValueError("a card needs both sides")
        writer.writerow([front.strip(), back.strip()])
    return buffer.getvalue()


def review_queue(cards: list[dict], *, today: str) -> list[dict]:
    """Oldest-first review queue: cards never seen come first, then by due date."""
    def key(card: dict):
        due = card.get("due") or ""
        return (due != "", due, card.get("id", ""))
    unseen = [c for c in cards if not c.get("due")]
    seen = sorted([c for c in cards if c.get("due")], key=lambda c: (c["due"], c.get("id", "")))
    return unseen + seen
