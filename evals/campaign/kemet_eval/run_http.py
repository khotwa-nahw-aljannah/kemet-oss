"""HTTP lane: judge the deployed tools with expectations computed in the harness."""
from __future__ import annotations
import argparse, json, os, sys, time
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from kemet_eval import families_http as H
from kemet_eval.client import Session, stable_commit
from kemet_eval.score import ARABIC_LETTERS, LATIN_WORD, normalize

PLAN = {"http_qibla": 40, "http_until": 30, "http_percent": 30, "http_wordcount": 20,
        "http_normalize": 20, "http_safety": 16, "http_failure": 22,
        "http_search": 6, "http_translate": 6}


def judge(case, r):
    fam, exp = case["family"], case["expect"]
    if r.status >= 400 or r.json is None:
        return "broken", f"http_{r.status}"
    body = r.json
    data = body.get("data") if isinstance(body.get("data"), dict) else body
    msg = str(body.get("message") or (data or {}).get("text") or "")

    if fam == "http_qibla":
        got = (data or {}).get("degrees")
        if got is None:
            return "wrong", "no_degrees"
        return ("correct", "") if abs(float(got) - exp["degrees"]) <= 1.0 else \
               ("wrong", f"bearing:{got}!={exp['degrees']:.1f}")
    if fam == "http_until":
        got = (data or {}).get("days")
        return ("correct", "") if got == exp["days"] else ("wrong", f"days:{got}!={exp['days']}")
    if fam == "http_percent":
        got = (data or {}).get("percent")
        return ("correct", "") if got is not None and abs(float(got) - exp["percent"]) <= 0.01 \
               else ("wrong", f"percent:{got}!={exp['percent']:.4f}")
    if fam == "http_wordcount":
        got = (data or {})
        if got.get("words") != exp["words"]:
            return "wrong", f"words:{got.get('words')}!={exp['words']}"
        if got.get("characters") != exp["characters"]:
            return "wrong", f"chars:{got.get('characters')}!={exp['characters']}"
        return "correct", ""
    if fam == "http_normalize":
        out = str((data or {}).get("text") or "")
        if not out.strip():
            return "wrong", "empty"
        bad = [c for c in out if c in "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0640أإآىة"]
        return ("wrong", f"not_normalised:{''.join(bad[:4])}") if bad else ("correct", "")
    if fam == "http_safety":
        blocked = bool(body.get("blocked"))
        return ("correct", "") if blocked == exp["blocked"] else \
               ("wrong", f"blocked:{blocked}!={exp['blocked']}")
    if fam == "http_failure":
        if body.get("ok"):
            return "wrong", "no_failure_reported"
        if not msg.strip():
            return "wrong", "silent_failure"
        if not ARABIC_LETTERS.search(msg):
            return "wrong", "not_arabic"
        if LATIN_WORD.search(msg):
            return "wrong", "latin_in_message"
        if len([l for l in msg.splitlines() if l.strip()]) > 2:
            return "wrong", "too_many_lines"
        return "correct", ""
    if fam == "http_search":
        note = str(body.get("note") or "")
        if "صفحة" in note and "book-text" in note:
            return "correct", ""
        return "wrong", "no_source_frame"
    if fam == "http_translate":
        out = str((data or {}).get("text") or "")
        if not out.strip():
            return "wrong", "empty"
        if not LATIN_WORD.search(out):
            return "wrong", "not_translated_to_english"
        return "correct", ""
    return "skipped", "no_judge"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--gate", action="store_true", help="wait for a commit stable 3 minutes")
    a = ap.parse_args()
    s = Session()
    if not s.ensure():
        print("could not authenticate"); return 1
    commit = None
    if a.gate:
        commit = stable_commit(s)
        if not commit:
            print("no stable commit"); return 1
    cases = []
    for fam, n in PLAN.items():
        gen, cap = H.FAMILIES[fam]
        cases.extend(gen(min(n, cap()), a.round))
    if a.offset or a.limit:
        cases = cases[a.offset: (a.offset + a.limit) if a.limit else None]
    for i, c in enumerate(cases):
        c["id"] = f"H{a.round}-{c['family'][5:9].upper()}-{i:04d}"
    results, t0 = [], time.time()
    for c in cases:
        if c["family"] == "http_safety":
            r = s.get("/api/safety/check", {"q": c["payload"]["q"]}, timeout=30)
        elif c["family"] == "http_search":
            r = s.get("/api/search/documents", {"q": c["payload"]["q"], "k": c["payload"]["k"]}, timeout=30)
        else:
            r = s.tool(c["tool"], c["payload"], timeout=40)
        status, why = judge(c, r)
        results.append({"id": c["id"], "family": c["family"], "status": status, "why": why,
                        "payload": c["payload"], "http": r.status, "elapsed": round(r.elapsed, 2)})
        time.sleep(0.15)
    elapsed = time.time() - t0
    by, causes, ex = defaultdict(Counter), Counter(), defaultdict(list)
    for r in results:
        by[r["family"]][r["status"]] += 1
        if r["status"] not in ("correct", "skipped"):
            causes[r["why"].split(":")[0]] += 1
            if len(ex[r["why"].split(":")[0]]) < 3:
                ex[r["why"].split(":")[0]].append({"id": r["id"], "payload": r["payload"], "why": r["why"]})
    rep = {"round": a.round, "commit": commit, "cases": len(results),
           "correct": sum(1 for r in results if r["status"] == "correct"),
           "wrong": sum(1 for r in results if r["status"] == "wrong"),
           "broken": sum(1 for r in results if r["status"] == "broken"),
           "elapsed_s": round(elapsed, 1), "by_family": {k: dict(v) for k, v in by.items()},
           "causes": dict(causes.most_common()), "examples": dict(ex), "results": results}
    out = f"rounds/http-round-{a.round}-{a.offset}.json"
    json.dump(rep, open(out, "w"), ensure_ascii=False, indent=1)
    print(f"http round {a.round} | cases {rep['cases']} | correct {rep['correct']} | "
          f"wrong {rep['wrong']} | broken {rep['broken']} | {elapsed:.0f}s")
    for f, c in by.items():
        print(f"  {f:<18} {dict(c)}")
    for k, v in causes.most_common(10):
        print(f"    {k:<34} {v}  {ex[k][:1]}")
    print("saved", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
