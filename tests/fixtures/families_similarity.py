"""تشابه إجابتين: اللي المفروض يعدّي واللي المفروض يتفرّق.

الدرس اللي دفع تمنه (١٧ ديسمبر ٢٠٢٦): لما صلّحت الدالة عشان تضيف حالة،
كسرت اللي كانت بتقبله. نسختي كانت بتشيل الأرقام الفارسية (۱۹۴۸) والحروف
اليونانية (α، Δ) وحالة الحروف اللاتينية، فـ«α» لوحدها كانت بتطلع فاضية
والأداة ترفض المقارنة، و«۱۹۴۸» ماتطابقش «1948».

فالعائلة دي بتقيس الاتجاهين مع بعض: الحاجات اللي لازم تفضل صح (٠٫٩ وأكتر)،
والحاجات اللي لازم تفضل غلط (٠٫٤ وأقل).
"""
from __future__ import annotations

import itertools

# (أ، ب) لازم يعدّوا: نفس الإجابة مكتوبة بشكل تاني.
SAME = []
for latin, arabic, persian in [("1948", "١٩٤٨", "۱۹۴۸"), ("25", "٢٥", "۲۵"),
                               ("7", "٧", "۷"), ("2026", "٢٠٢٦", "۲۰۲۶"),
                               ("0.5", "٠٫٥", "۰٫۵"), ("100", "١٠٠", "۱۰۰")]:
    SAME += [(latin, arabic), (latin, persian), (arabic, persian)]

for greek in ("α", "β", "γ", "Δ", "θ", "λ", "π", "ω", "Ω", "Σ"):
    SAME.append((greek, greek))
    SAME.append((f"{greek} = ٥", f"{greek} = 5"))

for a, b in [("Photosynthesis", "photosynthesis"), ("MITOCHONDRIA", "mitochondria"),
             ("DNA", "dna"), ("Osmosis", "osmosis"), ("PH", "ph")]:
    SAME.append((a, b))

for arabic_a, arabic_b in [("أحمد", "احمد"), ("إجابة", "اجابة"), ("مصطفى", "مصطفي"),
                           ("درجة", "درجه"), ("٢٦ نيوتن", "26 N"), ("١٠ سم", "10 cm"),
                           ("٥ كجم", "5 kg"), ("٣ مول", "3 mol")]:
    SAME.append((arabic_a, arabic_b))

# (أ، ب) لازم يتفرّقوا: إجابات مختلفة فعلاً.
DIFFERENT = [
    ("١٨٨١", "١٨٨٢"), ("3س² + 6س − 9", "3س² − 6س + 9"),
    ("٢٦ نيوتن", "٢٦ كجم"), ("٢٦ نيوتن", "٢٦ جول"), ("٥ سم", "٥ مم"),
    ("عجلة", "سرعة"), ("الطردي المحفز", "الطردي غير المحفز"),
    ("−٢/لو²س + ث", "٨ن + ٧"), ("٧ م/ث", "٨ن + ٧"), ("α", "β"),
    ("Δ", "Ω"), ("١٩٤٨", "١٩٤٩"), ("10^12", "10^13"),
    ("الحديد", "النحاس"), ("التكاثر", "التنفس"), ("مصطفى", "محمود"),
    ("0.5", "0.05"), ("٢٥٪", "٥٢٪"), ("3/4", "4/3"), ("sin", "cos"),
]


def gen_similarity(n, seed=1):
    cases = []
    for a, b in SAME:
        cases.append({"family": "similarity", "payload": {"first": a, "second": b},
                      "text": f"{a} <> {b}", "expect": {"at_least": 0.9},
                      "why": "نفس الإجابة بشكل تاني"})
    for a, b in DIFFERENT:
        cases.append({"family": "similarity", "payload": {"first": a, "second": b},
                      "text": f"{a} <> {b}", "expect": {"at_most": 0.4},
                      "why": "إجابتين مختلفتين"})
    return cases[:n]


def similarity_capacity(root=None):
    return len(SAME) + len(DIFFERENT)


FAMILIES = {"similarity": (gen_similarity, similarity_capacity)}
