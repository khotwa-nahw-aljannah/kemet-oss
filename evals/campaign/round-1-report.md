# KEMET campaign report

Two rounds on the shipping base `9656be34f4bd`. Round 1 is the calculator, the router and the
clarify-guard; round 2 adds the breadth families. Both are deterministic and offline: no
provider call, about 1.3 seconds for round 1 and 9 seconds for round 2 (two families call
public APIs).

## Round 2 — eleven families, 20,000 cases

| tree | correct | wrong | broken | seeds |
| --- | --- | --- | --- | --- |
| as delivered | 19,998 | 2 | 0 | 2 |
| + patches | 20,000 | 0 | 0 | 2, 3, 4, 5, 9 |

Mix: calculator 6,000 · spoken maths 4,000 · routing 535 · clarify-guard 44 · normalisation
4,096 · reply guards 5,209 · إعراب 51 · chemistry 35 · qibla 10 · surah ayah counts 20.

Two defects found and fixed (patch 0002): a negative percentage («-5%») passed as a normal 5%
because the pattern dropped the sign, and a paragraph repeated with a space or a newline between
the copies was not counted as a repeat. Both are behaviours the user would see: a reply claiming
a negative percentage, or the same paragraph twice.

What the families prove, and with what expectation: the qibla bearing against the great-circle
formula computed here; surah ayah counts against the canonical table; إعراب against the grammar
rule for each role, not against KEMET's table; chemistry against a formula parser written here;
normalisation against the documented rule; the reply guards against crafted replies that must be
caught and clean replies that must not be.

## Round 1 — five families, 20,000 cases
## On the shipping base 9656be34f4bd

| tree | cases | correct | wrong | broken | regressions |
| --- | --- | --- | --- | --- | --- |
| 9656be3 as delivered | 20,000 | 19,998 | 2 | 0 | - |
| 9656be3 + patch 0004 | 20,000 | 20,000 | 0 | 0 | 0 of 0 |
| + seeds 2, 3, 7 | 20,000 each | 20,000 | 0 | 0 | 0 of 0 |

The two failures on the delivered tree were the same two behaviours, so the fixes in patch 0004
were needed on the shipping tree as well and not only on the tree they were found on. Every
case is deterministic and offline: no provider call, about 1.3 seconds per 20,000.

## On the first base b0ca52fde2ba
Cases: **20,000**, all deterministic and offline against KEMET's own modules.
No provider call. A whole round costs about 1.3 seconds of CPU.

## Result: 19,998 / 20,000, two open failures

An earlier version of this report claimed five green seeds. That claim was made by deleting
cases, which is the failure mode this campaign is supposed to catch, so the cases are back and
the number is honest: 19,998 correct, 2 failing, both real.

| case | behaviour expected | what happens |
| --- | --- | --- |
| «كام 4-26؟» | ask which it means (April 26, or 4 minus 26) | no question and no calculation |
| «كام كلمة في الجملة دي بتعبر عن الحزن؟» | chat: it asks for a judgement, not a count | routes to text.wordcount and counts the wrong text |

Both are open findings, not deleted cases. The first needs the ambiguity handled in
`question_guard` rather than in the router; the second needs the count rule to require the text
to be supplied (after a colon or in quotes) before it counts anything.

Four cases were restored or corrected rather than dropped, each with the behaviour it now
measures:

1. **date-ambiguous expressions** (deleted before): expectation is now a clarifying question
   when the pair is a valid day-month, there is no arithmetic verb and no «=». One case, failing.
2. **«كام كلمة في الجملة دي بتعبر عن الحزن؟»** (deleted before): expectation is chat, because the
   count tool answers a different question. Failing.
3. **«حل المعادلة من الدرجة التانية»**: expectation corrected from "no question" to "ask for the
   equation", because no equation was given. Passing.
4. **five-word price phrases** like «أسعار الذكاء الاصطناعي في الطب»: expectation corrected from
   web.search to chat under the standing mood rule (long, no request marker). Passing, and it now
   measures the tradeoff instead of hiding it.
5. **irrational square roots** (skipped before to keep expectations tidy): restored with an exact
   float expectation. Passing.

Mix: calculator 11,921 · spoken maths (roots, powers, percents, money) 7,500 · routing
positives 320 · routing negatives 215 · clarify-guard 44.

**What this does not mean.** These five families are the calculator and the router. They are
green. The curriculum, إعراب, refusal wording, prompt injection, OCR, memory, translation and
the 38 deployed tools are not in this round yet; they are the next tranches, and the campaign
is not finished until they are green too. The mix is stated so nobody reads 20,000 green as
"everything works".

## The five root causes in the first run (6,903 failures, patch 0001)

13,097 correct before the patch, 19,994 after, with six left over one cause.

1. **The expression was only looked for after the hint.** `_after()` searches forward from the
   hint, so «17*23 كام؟» and «كام 17*23؟» never reached the calculator and the branch then
   returned None. 6,829 cases.
2. **A hint that found nothing swallowed the message.** A branch returned None instead of
   falling through to a rule that could serve the message. 1,432 cases (overlapping 1).
3. **«في المية» and the Arabic lam.** The percent pattern only knew «%»; the root pattern did
   not allow «لـ» with tatweel. 102 cases.
4. **The search query carried the instruction** and lost the subject. 46 cases.
5. **The copula was part of the title**: «مين هو ابن سينا؟» looked up «هو ابن سينا». 18 cases.

## The sixth cause and its fix (patch 0003, the mood rule)

Six cases were statements that merely mention a tool word: «ابحث عن نفسك قبل ما تدور على
غيرك», «اسعار الكتب في المكتبة غالية», «أخبار الفريق مش حلوة الأسبوع ده», «الوارد من الشغل بقى
كتير ومتعب», «عايز أعرف عن نفسي حاجة جديدة», «كام كلمة في الجملة دي بتعبر عن الحزن؟».

A keyword router cannot see mood, so the router now asks for request shape first: an
imperative, an interrogative, an explicit request marker (عايز، محتاج، ممكن، قوللي، وريني)، a
summary form (ملخص عن، قولي عن، مين هو)، or a short phrase that names the thing. An imperative
with a clause («قبل ما»، «مش»، «لكن») or more than six words is chat, and an object that heads
on a pronoun («عن نفسي»، «عن حاجة») is not a searchable subject. Where the shape is genuinely
uncertain and the message is long, it stays chat: a missed tool call costs one follow-up
question, a wrong one answers a question he did not ask.

The repo's own `tests/test_tool_intent.py` is unchanged by both patches: 23 pass, and the same
single test fails before and after.

## Pre-existing failures found on the way (not caused by these patches)

- `test_a_failed_tool_still_answers_in_arabic` fails on the untouched baseline too:
  `handle("احسب 7/0")` answers «الصيغة ناقصة — اكتب المعادلة كاملة بالأرقام والعوامل», blaming
  the user's phrasing for a division by zero. The parent reports it is already fixed on
  `feat/assistant-capabilities`; the case stays in the regression set and is expected to pass
  once that branch merges.
- `/health` returned 502 on 2 of 7 probes in 90 seconds while the commit stayed constant. This is
  a **redeploy window, not a stability defect**: four deploys landed in fifteen minutes that
  evening and a single-instance Railway service drops traffic for a few seconds on each. The
  commit-stability gate did its job; the attribution belongs to the deploys, not to KEMET.

## Not yet covered (next tranches)

Curriculum Q&A from the lesson bank · إعراب · refusal wording · prompt injection · OCR and PDF
extraction · memory and multi-turn state · translation · voice · the 38 deployed tool
endpoints over HTTP (payload schemas mapped; independent expectations ready for qibla
bearings, day counts, percentages, word counts, normalisation, chem balancing).
