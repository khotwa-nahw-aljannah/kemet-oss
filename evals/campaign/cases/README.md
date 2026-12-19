# Frozen case files for the live lane

live-golden60.jsonl — the repo own 60-question bank (evals/golden50.json: 50 ordinary plus 10 injection), frozen one case per line with its success phrases, failure phrases, language, type and gate flag.

Frozen on purpose: the questions are not mine, they are the ones the project already agreed to be judged on, and freezing them means a round cannot quietly drop the ones that fail. The live lane needs provider capacity and a stable commit; until then the file waits here rather than in memory.

Scoring: a case passes when at least one must_any phrase appears and no must_none phrase does, after the normalisation in kemet_eval/score.py.
