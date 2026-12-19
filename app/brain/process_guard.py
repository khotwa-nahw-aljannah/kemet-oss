"""بند ٨: الأدوات بدون عملية خارجية.

كل أداة بيستدعيها الموديل لازم تشتغل ببايثون جوه العملية — مفيش `subprocess`
ولا `os.system` ولا `eval`/`exec`. الاستثناءات الوحيدة هي مسارات الوسائط اللي
بتحتاج ffmpeg/espeak فعليًا (`ALLOWED`)، وهي مش أدوات بيتادى عليها من قايمة
الأدوات. أي ملف جديد بيستخدم استدعاء خارجي = فشل الاختبار، عشان مايتضافش بالغلط.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
APP = ROOT / "app"

# مسارات الوسائط: ffmpeg/espeak مش بديلهم بايثون خالص.
ALLOWED = {"tts.py", "image_gen.py", "local_stt.py", "video_gen.py", "process_guard.py"}

PATTERN = re.compile(r"\b(subprocess|os\.system|os\.popen|eval\(|exec\()")


def scan(root: Path | None = None) -> list[dict]:
    """كل استدعاء خارجي في `app/` بره القايمة المسموحة."""
    base = Path(root or APP)
    findings: list[dict] = []
    for path in sorted(base.rglob("*.py")):
        if path.name in ALLOWED:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            match = PATTERN.search(line)
            if match:
                findings.append({
                    "file": str(path.relative_to(base)),
                    "line": number,
                    "call": match.group(1),
                })
    return findings


def clean(root: Path | None = None) -> bool:
    return not scan(root)
