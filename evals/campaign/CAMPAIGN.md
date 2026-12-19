# KEMET mass-test campaign

Ahmed's instruction (16 Dec 2026): run 20,000 tests, fix everything that fails, then run
20,000 new ones together with the failures as regression, and repeat until a round has no
errors. Not curriculum only: everything, in every area. The target is an assistant, not a
study bot.

## Shape of a round

- Round 1: 20,000 independent cases. Round N: every case that failed in round N-1 (as a
  regression case that must now pass) plus 20,000 freshly generated cases.
- A round is green only when it has zero failures. Then it is reported.
- Every case is one behaviour with one expected result. Cases are drawn from generators with
  a documented combinatoric capacity, and a round asserts its own size, so a round can never
  be padded by repeating a case in different words.

## Two lanes

**Deterministic lane (the backbone).** Cases are judged offline against KEMET's own modules
(`app.tool_intent`, `app.calc`, `app.question_guard`, the tool implementations), with the
expected value computed independently in the harness. No provider call, no quota, thousands
of cases per second. Tool routing, arithmetic and spoken maths, clarify-guard behaviour,
formatting, refusal wording, failure behaviour, units, dates, OCR extraction, injection
resistance and memory state all belong here.

**Live lane (a small paced sample).** Only what genuinely needs the model: answer quality on
curriculum questions, translation, register, refusals as actually said. Serial, paced, a few
hundred per round, spread across subjects. It is added when provider capacity allows and it
never carries the round.

Both lanes count toward a round. A round is clean only when both are clean.

## Scoring rules (the harness owner's, recorded verbatim so a round is reproducible)

Normalisation: strip tashkeel and tatweel; أإآ→ا, ى→ي, ة→ه; Arabic-Indic digits to ASCII;
spelled-out numbers to digits; unify units; lowercase; strip punctuation.

A reply is **correct** when any of these holds:
- the expected answer appears after normalisation (exact substring), or
- token coverage ≥ 0.80 with 0.85 spelling tolerance, or
- window similarity ≥ 0.88, or
- it names the right choice number ("الإجابة الصحيحة: 2)" or "**4**").

It is **broken** when the reply is empty, HTTP ≥ 400 after one retry, over 60s, or a service
line ("خد وقت أطول من", "مش قادر أجاوب", "مش قادر أطلع رد", "لسه بيفكر", "مفيش موديل").

Anything else is **wrong**. Every case also records elapsed_s, attempts and http_status.

Property checks (used where a key cannot express the behaviour): must-contain-any,
must-not-contain, Arabic-only with a Latin-word budget, max lines, no traceback, min length.

## Families and their capacity (round 1)

| family | what it proves | capacity |
| --- | --- | --- |
| calc | arithmetic is computed exactly, whichever way it is asked | 500,000 |
| math_words | word problems (roots, powers, percents, money) become expressions | 20,000 |
| route_pos | a determinate request reaches the right tool with the right argument | 328 |
| route_neg | explanation and statements do not get captured by a tool | 216 |
| guard | a bare command with no subject gets one clarifying question, a complete one does not | 44 |

Round 1 mix: calc 11,912 · math_words 7,500 · route_pos 328 · route_neg 216 · guard 44.
The mix is skewed to the calculator because those are the families implemented so far; the
report states the mix rather than implying even coverage. Next tranches: curriculum Q&A from
the lesson bank, إعراب, refusal wording, prompt injection, OCR/PDF extraction, memory and
multi-turn state, translation, and the deployed tool endpoints over HTTP.

## No case is deleted to reach green

A case moves between pass and fail; it never disappears. If an expectation was wrong, the case
stays and the expectation is corrected, with one line saying what the correct behaviour is. If the
input is genuinely ambiguous, the case stays and the expected behaviour is the honest one: KEMET
asks which thing the user meant, because that ambiguity is what he will actually hit. If the
correct expectation cannot be stated, the case stays failing and is reported as an open question.
A family that is wrong in principle is rewritten whole, with the reason recorded, and the old and
new versions both appear in the round report. Deleting a case is the easiest way to make a round
green and the fastest way to stop measuring anything.

## Root-cause discipline

A failure never gets its own fix. Failures are grouped by cause first; one cause gets one
patch, and the report says how many cases that patch cleared. Round 1 turned 6,903 failures
into five causes and one patch.

## Regression replay

`--regression rounds/round-N.json` loads every case that failed in round N, dedupes it, and adds
it to round N+1 as a case that must now pass. The round total becomes 20,000 new cases plus the
previous failures, and the report counts regressions separately (`regression N (failed M)`), so a
fix that quietly breaks an old case cannot hide inside a green headline.

## Stability gate

Before a round: read `commit` from `/health`, and start only when it has been unchanged for
three minutes. If the commit changes mid-round, the round is void and is re-run. `--resume`
only ever applies to the same commit. The live service returned 502 on 2 of 7 probes
during round 1, which was a redeploy window rather than a crash, so this gate is not optional.

## Running it

    KEMET_SRC=~/work/kemet python3 kemet_eval/run_round.py --round 1
    KEMET_SRC=~/work/kemet python3 kemet_eval/run_round.py --round 2 --out rounds/round-2.json

Output: `rounds/round-N.json` (every case and verdict) plus a printed summary of cases,
correct, wrong, broken and causes. The sandbox has no Postgres, so the repo's DB-backed
pytest suite cannot run here; pure test modules are run with `run_pure.py`.
