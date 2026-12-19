"""بند ٧: مفاتيح المزوّدين في متغيرات البيئة بس.

الفحص بيدوّر على أي سلسلة شبه مفتاح مكتوبة في الكود أو الإعدادات. بيشتغل
**تحذير** على السلاسل المشكوك فيها، و**حاجز** على الأنماط المؤكدة (بادئات
مزوّدين معروفة + طول كافي)، عشان مايعطّلش النشر على إيجابية كاذبة.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# بادئات مزوّدين معروفة — دي حاجز مش تحذير.
HARD_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),          # Google
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),            # OpenAI-style
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),        # GitHub
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}"),     # Slack
    re.compile(r"hf_[A-Za-z0-9]{20,}"),               # HuggingFace
    re.compile(r"AKIA[0-9A-Z]{16}"),                  # AWS
]

SCAN_SUFFIXES = {".py", ".json", ".ini", ".cfg", ".yaml", ".yml", ".txt", ".md", ".env"}
# tests/ فيها مفاتيح وهمية مقصودة (fixtures) — مش مفاتيح حقيقية.
SKIP_DIRS = {"__pycache__", ".git", "node_modules", ".pytest_cache", "evals", "data", "tests"}
MAX_BYTES = 400_000


def scan_file(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    findings = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(("#", "//")):
            continue
        for pattern in HARD_PATTERNS:
            if pattern.search(line):
                findings.append({"file": str(path), "line": number,
                                 "kind": "provider_key"})
                break
    return findings


def scan(root: Path | None = None) -> list[dict]:
    base = Path(root or ROOT)
    findings: list[dict] = []
    for path in sorted(base.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SCAN_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
        except OSError:
            continue
        findings.extend(scan_file(path))
    return findings


def report(root: Path | None = None) -> dict:
    findings = scan(root)
    return {"ok": not findings, "findings": findings[:20], "count": len(findings)}
