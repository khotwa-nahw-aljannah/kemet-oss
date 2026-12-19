"""Shared provider error base.

Both provider adapters raise a subclass of :class:`ProviderError`, so the
delivery worker can tell a definitive rejection (the provider answered and
refused the request, nothing was sent) apart from an outcome it cannot know
(a timeout, a provider 5xx, a broken response).
"""

from __future__ import annotations

import re
from typing import Any


class ProviderError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        retry_after: float | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable
        # Seconds the provider asked us to wait, when it said so.
        self.retry_after = retry_after

    @property
    def definitive(self) -> bool:
        """True when the provider refused the request, so nothing was sent."""

        return (
            self.status_code is not None
            and 400 <= self.status_code < 500
        )


def retry_after_seconds(headers) -> float | None:
    """The provider's own Retry-After, in seconds, when it sent one."""

    if headers is None:
        return None
    raw = headers.get("Retry-After")
    if raw is None:
        return None
    try:
        value = float(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return max(0.0, value)


_RETRY_AFTER_IN_TEXT = re.compile(r"retry\s+after\s+(\d+)", re.IGNORECASE)


def retry_after_from_body(body: Any) -> float | None:
    """The provider's own wait when it is carried in the response body.

    Telegram says it in ``parameters.retry_after`` and repeats it in the
    description ("Too Many Requests: retry after 12"); it sends no
    Retry-After header at all, so a header-only reader misses the wait on
    the one channel where the limit is hit most.
    """

    if not isinstance(body, dict):
        return None

    parameters = body.get("parameters")
    if isinstance(parameters, dict):
        value = parameters.get("retry_after")
        if isinstance(value, bool):
            value = None
        if isinstance(value, (int, float)):
            return max(0.0, float(value))
        if isinstance(value, str):
            try:
                return max(0.0, float(value.strip()))
            except ValueError:
                pass

    description = body.get("description")
    if isinstance(description, str):
        match = _RETRY_AFTER_IN_TEXT.search(description)
        if match:
            return max(0.0, float(match.group(1)))

    # WhatsApp and the other Meta-shaped errors nest the object under
    # "error", with a free-form error_data beside a human message. Read the
    # body first and let the caller fall back to the header: whether that
    # header is ever sent is the provider's business, not something to
    # assume either way.
    error = body.get("error")
    if isinstance(error, dict):
        error_data = error.get("error_data")
        if isinstance(error_data, dict):
            value = error_data.get("retry_after")
            if isinstance(value, bool):
                value = None
            if isinstance(value, (int, float)):
                return max(0.0, float(value))
            if isinstance(value, str):
                try:
                    return max(0.0, float(value.strip()))
                except ValueError:
                    pass
        message = error.get("message")
        if isinstance(message, str):
            match = _RETRY_AFTER_IN_TEXT.search(message)
            if match:
                return max(0.0, float(match.group(1)))

    return None


__all__ = ["ProviderError", "retry_after_from_body", "retry_after_seconds"]
