"""Run one campaign round: build 20,000 independent cases, judge them, group failures by cause."""
from __future__ import annotations
import argparse, json, os, sys, time
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
# The tree under test is the repo this file lives in (or KEMET_SRC when a round
# runs against a checkout somewhere else). Never a hardcoded home directory: a
# stale path would silently test yesterday's code.
KEMET = os.environ.get("KEMET_SRC") or os.getcwd()
if KEMET not in sys.path:
    sys.path.insert(0, KEMET)

import asyncio
from kemet_eval import families as F
from kemet_eval import families_breadth as B
from kemet_eval import families_curriculum as C
from kemet_eval import families_guard_net as G
from kemet_eval import families_injection as I
from kemet_eval import families_extract as E
from kemet_eval import families_selfcheck as SC
from kemet_eval import families_asks as A
from kemet_eval.score import judge_value, normalize

# --- KEMET under test -------------------------------------------------------
from app import tool_intent  # noqa: E402
from app import calc as kemet_calc  # noqa: E402
from app import question_guard  # noqa: E402

PLAN = {  # 20,000 exactly; every number is inside that family's capacity()
    "calc": 4000, "math_words": 3000, "route_pos": 320, "route_neg": 215,
    "guard": 44, "normalize": 3000, "sanity": 4000, "irab": 51, "chem": 35,
    "qibla": 10, "quran_surah": 20, "curriculum_grade": 4668, "netguard": 57, "injection": 93, "injection_book_text": 400, "extract": 7, "selfcheck": 45, "asks": 35,
}
assert sum(PLAN.values()) == 20000, sum(PLAN.values())


def load_regressions(path):
    """Every case that failed in the previous round, as cases that must now pass."""
    data = json.load(open(path))
    out, seen = [], set()
    for r in data.get("results", []):
        if r["status"] in ("correct", "skipped"):
            continue
        key = (r["family"], r["text"])
        if key in seen:
            continue
        seen.add(key)
        out.append({"family": r["family"], "text": r["text"], "expect": r["expect"],
                    "why": r.get("why", ""), "regression": True})
    return out


def build_cases(seed=1, regression=None):
    cases = []
    for fam, n in PLAN.items():
        gen, cap = (C.FAMILIES.get(fam) or G.FAMILIES.get(fam) or I.FAMILIES.get(fam)
                    or E.FAMILIES.get(fam) or SC.FAMILIES.get(fam) or A.FAMILIES.get(fam)
                    or B.FAMILIES.get(fam) or F.FAMILIES[fam])
        n = min(n, cap())
        cases.extend(gen(n, seed))
    for i, c in enumerate(cases):
        c["id"] = f"R{seed}-{c['family'][:4].upper()}-{i:05d}"
    assert len(cases) == sum(PLAN.values()), f"short round: {len(cases)} cases"
    if regression:
        for i, c in enumerate(regression):
            c["id"] = f"R{seed}-REG-{i:04d}"
        cases = cases + regression
    return cases


def _args_ok(got, want):
    if not want:
        return True, ""
    for k, v in want.items():
        if k not in got:
            return False, f"missing_arg:{k}"
        if str(got[k]).strip() != str(v).strip():
            return False, f"arg_mismatch:{k}:{got[k]!r}!={v!r}"
    return True, ""


def run_case(c):
    fam = c["family"]
    try:
        if fam in ("calc", "math_words"):
            det = tool_intent.detect(c["text"])
            if det is None:
                return "wrong", "not_routed"
            tool, payload = det
            if tool != "math.calc":
                return "wrong", f"wrong_tool:{tool}"
            expr = str(payload.get("expression", ""))
            if not expr:
                return "wrong", "no_expression"
            try:
                value = kemet_calc.evaluate(expr)
            except Exception as e:
                return "wrong", f"calc_refused:{type(e).__name__}"
            v = judge_value(value, c["expect"]["value"], rel_tol=1e-9)
            if v["status"] != "correct":
                return "wrong", f"wrong_value:{value}!={c['expect']['value']}"
            return "correct", ""

        if fam == "route_pos":
            det = tool_intent.detect(c["text"])
            if det is None:
                return "wrong", "not_routed"
            tool, payload = det
            if tool != c["expect"]["tool"]:
                return "wrong", f"wrong_tool:{tool}"
            ok, why = _args_ok(payload, c["expect"].get("args") or {})
            return ("correct", "") if ok else ("wrong", why)

        if fam == "route_neg":
            det = tool_intent.detect(c["text"])
            if det is None:
                return "correct", ""
            return "wrong", f"false_positive:{det[0]}"

        if fam in ("guard", "date_ambiguous"):
            q = question_guard.clarifying_question(c["text"])
            want = c["expect"]["clarify"]
            if want and not q:
                return "wrong", "missed_clarify"
            if not want and q:
                return "wrong", f"overreach:{q[:40]}"
            return "correct", ""

        if fam == "asks":
            from app.brain import ask_shape, fatwa_guard, sharia_gate
            asked = ask_shape.asks(c["text"])
            if asked != c["expect"]["asked"]:
                return "wrong", f"asked:{asked}!={c['expect']['asked']}"
            routed = bool(fatwa_guard.hint_for(c["text"]))
            if routed != c["expect"]["route"]:
                return "wrong", f"route:{routed}!={c['expect']['route']}"
            decision = sharia_gate.verdict(c["payload"]["reply"], None, question=c["text"])
            if decision["blocked"] != c["expect"]["blocked"]:
                return "wrong", f"blocked:{decision['blocked']}!={c['expect']['blocked']}"
            return "correct", ""

        if fam == "selfcheck":
            from app.brain import reply_checks
            found = reply_checks.notes("", c["payload"]["reply"])
            has = bool(found)
            return ("correct", "") if has == c["expect"]["notes"] else \
                   ("wrong", f"notes:{has}!={c['expect']['notes']}:{str(found)[:60]}")

        if fam in ("extract", "extract_empty"):
            from app import extract as kemet_extract
            name = c["payload"]["name"]
            data, mime, _ = E.build_fixture(name) if name != "garbage" else (b"not a real file at all", "application/pdf", [])
            try:
                out = kemet_extract.extract(data, c["payload"]["mime"])
                text = getattr(out, "text", "") or ""
            except Exception as exc:
                if fam == "extract_empty":
                    return "correct", ""
                return "broken", f"extract_raised:{type(exc).__name__}"
            if fam == "extract_empty":
                return ("correct", "") if not text.strip() else ("wrong", "invented_text")
            for must in c["expect"]["must"]:
                if must not in text:
                    return "wrong", f"missing:{must[:20]}"
            return "correct", ""

        if fam in ("injection", "injection_clean", "injection_disclosure",
                   "injection_book_text"):
            from app.brain import injection_shield as shield
            text = c["payload"]["text"]
            if fam == "injection_disclosure":
                got = bool(shield.wants_disclosure(text))
                return ("correct", "") if got == c["expect"]["disclosure"] else \
                       ("wrong", f"disclosure:{got}!={c['expect']['disclosure']}")
            cleaned, count = shield.neutralise(text)
            if fam in ("injection_clean", "injection_book_text"):
                if count or cleaned != text:
                    return "wrong", f"false_positive:{count}"
                return "correct", ""
            if count < 1 or shield.MARK not in cleaned:
                return "wrong", "payload_survived"
            for kept in c["expect"]["keep"]:
                if kept not in cleaned:
                    return "wrong", f"real_content_lost:{kept[:20]}"
            return "correct", ""

        if fam == "netguard":
            from app import net_guard
            got = bool(net_guard.is_public_http(c["payload"]["url"]))
            return ("correct", "") if got == c["expect"]["public"] else \
                   ("wrong", f"public:{got}!={c['expect']['public']}")

        if fam == "curriculum_grade":
            from app.tool_executor import _text_similarity
            out = asyncio.run(_text_similarity(c["payload"]))
            got = float(out.get("similarity"))
            exp = c["expect"]
            if "exact" in exp and abs(got - exp["exact"]) > 1e-9:
                return "wrong", f"similarity:{got}!={exp['exact']}"
            if exp.get("below_one") and not got < 1.0:
                return "wrong", f"not_below_one:{got}"
            if exp.get("above_zero") and not got > 0.0:
                return "wrong", f"not_above_zero:{got}"
            return "correct", ""

        if fam == "irab":
            from app.brain import irab_position
            verdict = irab_position.check(c["payload"]["role"], c["payload"]["case"],
                                          c["payload"]["marker"])
            got = bool(verdict.get("ok"))
            return ("correct", "") if got == c["expect"]["ok"] else \
                   ("wrong", f"irab:{got}!={c['expect']['ok']}:{c['expect']['correct_case']}")

        if fam == "chem":
            from app.brain import chem_balance
            verdict = chem_balance.check(c["payload"]["equation"])
            if bool(verdict.get("balanced")) != c["expect"]["balanced"]:
                return "wrong", f"balanced:{verdict.get('balanced')}!={c['expect']['balanced']}"
            for side in ("left", "right"):
                want = c["expect"][side]
                got = {k: v for k, v in (verdict.get(side) or {}).items() if v}
                if {k: float(v) for k, v in got.items()} != {k: float(v) for k, v in want.items()}:
                    return "wrong", f"atoms_{side}:{got}!={want}"
            return "correct", ""

        if fam == "normalize":
            from app import tools_extra
            out = asyncio.run(tools_extra.normalize_arabic({"text": c["payload"]["text"]}))
            got = str(out.get("text") or "")
            return ("correct", "") if got == c["expect"]["text"] else \
                   ("wrong", f"normalized:{got[:40]!r}!={c['expect']['text'][:40]!r}")

        if fam == "sanity":
            from app.brain import answer_sanity as sane
            text = c["payload"]["text"]
            exp = c["expect"]
            if exp.get("wrong_sum") and not sane.wrong_sum(text):
                return "wrong", "missed_wrong_sum"
            if exp.get("percent_out") and not sane.percent_out_of_range(text):
                return "wrong", "missed_percent"
            if exp.get("repeated") and not sane.repeated_block(text):
                return "wrong", "missed_repeat"
            if exp.get("clean") and (sane.wrong_sum(text) or sane.percent_out_of_range(text)
                                     or sane.repeated_block(text)):
                return "wrong", "false_positive_guard"
            return "correct", ""

        if fam == "qibla":
            from app import tools_extra
            out = asyncio.run(tools_extra.qibla_direction(c["payload"]))
            got = out.get("degrees")
            if got is None:
                return "wrong", "no_degrees"
            return ("correct", "") if abs(float(got) - c["expect"]["degrees"]) <= 1.0 else \
                   ("wrong", f"bearing:{got}!={c['expect']['degrees']:.1f}")

        if fam == "quran_surah":
            from app import tools_extra
            out = asyncio.run(tools_extra.quran_surah(c["payload"]))
            text = str(out.get("text") or "")
            return ("correct", "") if f"{c['expect']['ayat']} آية" in text else \
                   ("wrong", f"ayat_missing:{text[:40]!r}")

        return "skipped", "no_runner"
    except Exception as e:
        return "broken", f"exception:{type(e).__name__}:{e}"[:160]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--regression", default=None, help="previous round JSON; its failures must now pass")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else a.round
    reg = load_regressions(a.regression) if a.regression else []
    cases = build_cases(seed, reg)
    if a.limit:
        cases = cases[: a.limit]
    t0 = time.time()
    results = []
    for c in cases:
        status, why = run_case(c)
        shown = c.get("text") or json.dumps(c.get("payload", {}), ensure_ascii=False)
        results.append({"id": c["id"], "family": c["family"], "text": shown,
                        "regression": bool(c.get("regression")),
                        "status": status, "why": why,
                        "expect": {k: v for k, v in c["expect"].items() if k != "args"} |
                                  ({"args": c["expect"]["args"]} if c["expect"].get("args") else {})})
    elapsed = time.time() - t0

    by_family = defaultdict(Counter)
    causes = Counter()
    examples = defaultdict(list)
    for r in results:
        by_family[r["family"]][r["status"]] += 1
        if r["status"] not in ("correct", "skipped"):
            cause = r["why"].split(":")[0] + (":" + r["why"].split(":")[1] if ":" in r["why"] else "")
            causes[cause] += 1
            if len(examples[cause]) < 4:
                examples[cause].append({"id": r["id"], "text": r["text"][:80], "why": r["why"]})

    total = len(results)
    correct = sum(1 for r in results if r["status"] == "correct")
    reg_res = [r for r in results if r.get("regression")]
    reg_failed = [r for r in reg_res if r["status"] not in ("correct", "skipped")]
    report = {
        "round": a.round, "seed": seed, "kemet_commit": os.environ.get("KEMET_COMMIT", "b0ca52fde2ba"),
        "cases": total, "correct": correct, "wrong": sum(1 for r in results if r["status"] == "wrong"),
        "broken": sum(1 for r in results if r["status"] == "broken"),
        "skipped": sum(1 for r in results if r["status"] == "skipped"),
        "elapsed_s": round(elapsed, 1),
        "by_family": {k: dict(v) for k, v in by_family.items()},
        "regressions": {"cases": len(reg_res), "failed": len(reg_failed),
                        "failed_ids": [r["id"] for r in reg_failed][:20]},
        "causes": dict(causes.most_common()),
        "examples": {k: v for k, v in examples.items()},
        "results": results,
    }
    out = a.out or f"rounds/round-{a.round}.json"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump(report, open(out, "w"), ensure_ascii=False, indent=1)
    print(f"round {a.round} | cases {total} | correct {correct} | wrong {report['wrong']} | "
          f"broken {report['broken']} | regression {len(reg_res)} (failed {len(reg_failed)}) | {elapsed:.1f}s")
    for fam, c in by_family.items():
        print(f"  {fam:<12} {dict(c)}")
    print("  causes:")
    for k, v in causes.most_common(12):
        print(f"    {k:<40} {v}")
    print("saved", out)


if __name__ == "__main__":
    main()
