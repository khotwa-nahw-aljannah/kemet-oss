"""Curriculum families, built from the real lesson bank in the tree.

`data/curriculum-lesson-bank-*.json`: 28 files, 34,259 rows, each with doc_id,
page, heading, body holding «السؤال / الاختيارات / الإجابة / الشرح».

Nothing here is reconstructed: the questions, the choices and the answer keys
are the bank's own rows. The expectations are forced by the text rather than
read off KEMET's code: identical text must score 1.0, text sharing no word must
score 0.0, and a longer answer must score below the same answer alone.
"""
from __future__ import annotations
import glob, json, os, random, re

BANK_GLOB = "data/curriculum-lesson-bank-*.json"
_ANSWER = re.compile(r"الإجابة\s*:\s*(.+)")
_QUESTION = re.compile(r"السؤال\s*:\s*(.+)")
_CHOICES = re.compile(r"الاختيارات\s*:\s*(.+)")


def load_bank(root=None):
    root = root or os.getcwd()
    """Every usable row of the real bank: question, choices, answer, doc, page."""
    rows = []
    for path in sorted(glob.glob(os.path.join(root, BANK_GLOB))):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        for row in data:
            body = str(row.get("body") or "")
            answer = _ANSWER.search(body)
            question = _QUESTION.search(body)
            if not answer or not question:
                continue
            choices = _CHOICES.search(body)
            rows.append({"file": os.path.basename(path), "doc_id": row.get("doc_id"),
                         "page": row.get("page"), "bank": row.get("bank"),
                         "question": question.group(1).strip(),
                         "answer": answer.group(1).strip(),
                         "choices": choices.group(1).strip() if choices else ""})
    return rows


def _tokens(text):
    """Tokens under the documented normalisation, Latin letters included."""
    out = re.sub(r"[^\u0621-\u064A0-9A-Za-z\s]", " ", str(text)).lower()
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        out = out.replace(source, target)
    return out.split()


def gen_curriculum_grade(n, seed, root=None):
    """Grading a student's answer against the bank's own answer key."""
    rows = load_bank(root)
    rng = random.Random(seed * 13 + 1)
    rng.shuffle(rows)
    cases = []
    for row in rows:
        if len(cases) >= n:
            break
        answer = row["answer"]
        if len(_tokens(answer)) < 2:
            continue
        # a) identical: the grader must say 1.0
        cases.append({"family": "curriculum_grade", "payload": {"first": answer, "second": answer},
                      "expect": {"exact": 1.0},
                      "why": "the bank's own answer against itself is a perfect match"})
        # b) same answer with one extra word: high, but not perfect
        longer = answer + " بالفعل"
        cases.append({"family": "curriculum_grade", "payload": {"first": answer, "second": longer},
                      "expect": {"below_one": True, "above_zero": True},
                      "why": "one extra word cannot be a perfect match"})
        # c) an answer sharing no word at all: must be 0.0
        mine = set(_tokens(answer))
        for other in rows[:200]:
            theirs = set(_tokens(other["answer"]))
            if mine and theirs and not (mine & theirs):
                cases.append({"family": "curriculum_grade",
                              "payload": {"first": answer, "second": other["answer"]},
                              "expect": {"exact": 0.0},
                              "why": "two answers with no word in common are not similar"})
                break
    return cases[:n]


def curriculum_grade_capacity(root=None):
    return len(load_bank(root)) * 3


FAMILIES = {"curriculum_grade": (gen_curriculum_grade, curriculum_grade_capacity)}
