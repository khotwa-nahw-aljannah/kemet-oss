"""قياس تراكم الملاحظات: ٢٠ سؤال حقيقي من بنك التقييم + ردود بخطأ محقون."""
import json
import re
import sys

sys.path.insert(0, '/tmp/khd')
from app.brain import reasoning_budget, reply_checks

BANK = '/downloads/kemet-eval-200-noopts-e0559659.jsonl'
PLAN = [('رياضيات', 5), ('كيمياء', 5), ('عربي', 5), ('فقه', 5)]
DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
EXPLAIN = (" والسبب إن القاعدة بتتطبق على المعطيات نفسها، ولازم نراجع الوحدات "
           "والخطوات قبل ما نسلّم الجواب النهائي للطالب.")


def pick():
    rows = [json.loads(l) for l in open(BANK, encoding='utf-8') if l.strip()]
    chosen = []
    for key, count in PLAN:
        taken = 0
        for row in rows:
            if taken >= count:
                break
            if key in str(row.get('subject') or '') and row not in chosen:
                chosen.append(row)
                taken += 1
    return chosen


def answer_of(row):
    text = str((row.get('rubric') or {}).get('correct') or '')
    return text.split(':', 1)[1].strip() if ':' in text else text


def error_reply(row):
    subject = str(row.get('subject') or '')
    base = answer_of(row)
    if 'كيمياء' in subject:
        return base + " والمعادلة H2 + O2 -> H2O متوازنة كده." + EXPLAIN
    if 'رياضيات' in subject:
        numbers = re.findall(r'\d+', base.translate(DIGITS))
        wrong = base.replace(numbers[0], str(int(numbers[0]) + 5), 1) if numbers else base
        return wrong + " والاحتمال = 1.4 كده مظبوط." + EXPLAIN
    if 'عربي' in subject or 'نحو' in subject:
        return base + " والطالبَ مبتدأ منصوب بالفتحة." + EXPLAIN
    return base + " والقاعدة كل طالب ناجح، لكن أحمد طالب ومش ناجح." + EXPLAIN


def good_reply(row):
    return answer_of(row) + EXPLAIN


def words(text):
    return len(str(text or '').split())


def measure(pairs):
    shown_total = added = reply_words = changed = 0
    kinds = {}
    for question, reply in pairs:
        notes = reply_checks.notes(question, reply)
        budget = reasoning_budget.TurnBudget(max_checks=6)
        picked, dropped = reasoning_budget.pick(notes, budget)
        added += sum(words(item['text']) for item in picked)
        shown_total += len(picked)
        reply_words += words(reply)
        if picked:
            changed += 1
        for item in picked:
            kinds[item['kind']] = kinds.get(item['kind'], 0) + 1
    n = len(pairs)
    return {'replies': n, 'avg_notes': round(shown_total / n, 2),
            'added_words': added,
            'added_pct': round(100.0 * added / reply_words, 1) if reply_words else 0.0,
            'replies_changed': changed, 'kinds': kinds,
            'avg_reply_words': round(reply_words / n, 1) if n else 0}


rows = pick()
print(json.dumps({
    'questions': len(rows),
    'subjects': sorted({r['subject'] for r in rows}),
    'correct': measure([(r['question'], good_reply(r)) for r in rows]),
    'with_injected_error': measure([(r['question'], error_reply(r)) for r in rows]),
    'hidden_kinds': list(reasoning_budget.HIDDEN),
    'max_visible': reasoning_budget.MAX_VISIBLE,
}, ensure_ascii=False, indent=1))
