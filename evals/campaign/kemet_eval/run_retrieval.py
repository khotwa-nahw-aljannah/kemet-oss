"""Retrieval wiring check: a bank question must retrieve its own chunk.

Deterministic and model-free. It asks the live /api/search/documents with the
question text exactly as the bank stores it, and expects the row's own doc_id to
appear in the top k. If the question cannot find its own source, no amount of
model quality saves the answer.
"""
from __future__ import annotations
import argparse, json, os, random, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from kemet_eval.client import Session, stable_commit
from kemet_eval.families_curriculum import load_bank


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--gate", action="store_true")
    a = ap.parse_args()
    rows = load_bank()
    rng = random.Random(a.seed)
    rng.shuffle(rows)
    sample = [r for r in rows if len(r["question"]) > 25][: a.n]
    s = Session()
    if not s.ensure():
        print("could not authenticate")
        return 1
    if a.gate:
        commit = stable_commit(s)
        print("commit", commit)
    hits, misses, errors = [], [], []
    for row in sample:
        r = s.get("/api/search/documents", {"q": row["question"][:180], "k": a.k}, timeout=30)
        if r.status != 200 or not r.json:
            errors.append({"doc_id": row["doc_id"], "http": r.status})
            continue
        note = str(r.json.get("note") or "")
        (hits if row["doc_id"].split(":")[-1] in note or row["doc_id"] in note else misses).append(
            {"doc_id": row["doc_id"], "question": row["question"][:70], "note": note[:120]})
    print(f"retrieval: {len(hits)}/{len(sample)} questions found their own chunk "
          f"(misses {len(misses)}, errors {len(errors)})")
    for m in misses[:5]:
        print("  MISS", m["doc_id"], "|", m["question"])
    for e in errors[:3]:
        print("  ERR ", e)
    os.makedirs("rounds", exist_ok=True)
    json.dump({"cases": len(sample), "hits": len(hits), "misses": misses, "errors": errors},
              open(f"rounds/retrieval-{a.seed}.json", "w"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
