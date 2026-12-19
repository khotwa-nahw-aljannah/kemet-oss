"""كاشف الهلوسة: مفيش سلطة متخيّلة في الرد.

الفحص اللي موجود بيشيل الأرقام اللي مالهاش مصدر. البند ده بيكمّل الفراغ اللي
جنبه: الرد بيقول «حسب منظمة الصحة العالمية» أو «وفق دراسة» أو «أكدت الوزارة»
من غير ما يكون فيه مصدر خلفه. الشاشة مالهاش بحث، فأي نسبة دي استنتاج مش نقل.

السلوك: بنعلّم العبارة اللي بتنسب (تتشطب في الواجهة زي الرقم)، والرد نفسه
مايتحذفش — الكلام الباقي بيفضل زي ما هو. وبنقول للمستخدم في سطر واحد إن
النسبة دي مش منقولة عن مصدر.

مفيش أي ادعاء إننا تحققنا من صحة الكلام: إحنا بنقول إنه مش منسوب لمصدر،
وده اللي نقدر نقوله بصدق.
"""

from __future__ import annotations

import re

# صيغ النسبة اللي بتدّي سلطة من غير مصدر.
ATTRIBUTION_PATTERNS = (
    r"حسب\s+[^\n.،؛]{2,40}",
    r"وفق(?:ًا|ا)?\s+[^\n.،؛]{2,40}",
    r"طبق(?:ًا|ا)?\s+[^\n.،؛]{2,40}",
    r"قالت?\s+[^\n.،؛]{2,40}",
    r"أعلنت?\s+[^\n.،؛]{2,40}",
    r"أكدت?\s+[^\n.،؛]{2,40}",
    r"دراس(?:ة|ات)\s+[^\n.،؛]{0,40}",
    r"منظمة\s+[^\n.،؛]{2,40}",
    r"بحسب\s+[^\n.،؛]{2,40}",
)

_COMPILED = tuple(re.compile(pattern) for pattern in ATTRIBUTION_PATTERNS)

NOTE = "النسبة دي مش منقولة عن مصدر متأكد منه، فشطبتها — الباقي كلامي أنا."


def attributions(reply: str) -> list[str]:
    """العبارات اللي بتنسب كلام لجهة، بترتيب ظهورها، من غير تكرار.

    «حسب منظمة الصحة العالمية» و«منظمة الصحة العالمية» بيتلاقوا في نفس الجملة؛
    بنسيب الأطول بس عشان الشطب مايحصلش مرتين على نفس الكلام.
    """
    text = str(reply or "")
    spans: list[tuple[int, int, str]] = []
    for pattern in _COMPILED:
        for match in pattern.finditer(text):
            phrase = match.group(0).strip()
            if phrase:
                spans.append((match.start(), match.end(), phrase))
    kept: list[tuple[int, int, str]] = []
    for start, end, phrase in sorted(spans, key=lambda item: (-(item[1] - item[0]), item[0])):
        if any(start >= k_start and end <= k_end for k_start, k_end, _ in kept):
            continue
        kept.append((start, end, phrase))
    kept.sort(key=lambda item: item[0])
    found: list[str] = []
    for _, _, phrase in kept:
        if phrase not in found:
            found.append(phrase)
    return found
