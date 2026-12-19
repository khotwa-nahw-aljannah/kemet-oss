"""KEMET drafting brain.

The brain turns an inbound message into a draft reply. It never sends:
every reply it writes goes through the existing outbox draft/approve path,
so the owner still reads the words before they leave.
"""

from app.brain.client import (
    BrainError,
    BrainNotConfigured,
    ChatMessage,
    OpenAIChatClient,
)
from app.brain.drafting import BrainService

__all__ = [
    "BrainError",
    "BrainNotConfigured",
    "BrainService",
    "ChatMessage",
    "OpenAIChatClient",
]
