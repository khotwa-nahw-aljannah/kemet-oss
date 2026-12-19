"""Mask anything that looks like a credential before it reaches a log line.

Exception messages from HTTP clients carry the URL they were talking to, and
provider error bodies carry key material. A log line is copied, shipped and
read by people who should not be handed a working token, so the scrubbing
happens here, once, and every risky log call goes through it.
"""

from __future__ import annotations

import re

_RULES = (
    # Authorization: Bearer <token>
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]{8,}"), r"\1 [redacted]"),
    # key=value pairs that name a credential
    (
        re.compile(
            r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|token|secret"
            r"|password|passwd|signature|sig)=([^&\s\"',]{4,})"
        ),
        r"\1=[redacted]",
    ),
    # Vendor key shapes: sk-..., AIza..., CF account tokens, JWTs.
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}"), "[redacted]"),
    (re.compile(r"\bAIza[A-Za-z0-9_\-]{10,}"), "[redacted]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}"), "[redacted]"),
    # Long hex and long base64-ish runs: app secrets, HMACs, account ids.
    (re.compile(r"\b[A-Fa-f0-9]{24,}\b"), "[redacted]"),
)


def scrub(value: object) -> str:
    """The same message with anything credential-shaped masked."""
    text = "" if value is None else str(value)
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return text
