"""نسخة واحدة على نفس الملف: قفل بين العمليات.

اتنين بيكتبوا على نفس قاعدة الحالة معناهم سقف يومي بيتحسب مرتين، أو
«اقتراح واحد في اليوم» بيتنفذ مرتين. القفل هنا بيمنع النسخة التانية من
الأساس، وبيقول سبب واضح بدل ما تسيب الكتابة تتلخبط.
"""
from __future__ import annotations

import contextlib
import fcntl
import os


class AlreadyRunning(RuntimeError):
    """نسخة تانية شغالة على نفس الملف."""


class InstanceLock:
    def __init__(self, path: str) -> None:
        self.path = path + ".lock"
        self._handle = None

    def acquire(self) -> "InstanceLock":
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        handle = open(self.path, "a+b")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            raise AlreadyRunning(f"نسخة تانية شغالة على {self.path}") from None
        self._handle = handle
        return self

    def release(self) -> None:
        if self._handle is None:
            return
        with contextlib.suppress(OSError):
            fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
        with contextlib.suppress(OSError):
            self._handle.close()
        self._handle = None

    @property
    def held(self) -> bool:
        return self._handle is not None

    def __enter__(self) -> "InstanceLock":
        return self.acquire()

    def __exit__(self, *_exc) -> None:
        self.release()


def is_held(path: str) -> bool:
    """هل فيه نسخة تانية شغالة؟ (بنسأل بقفل مؤقت ونفكّه)."""
    probe = InstanceLock(path)
    try:
        probe.acquire()
    except AlreadyRunning:
        return True
    except OSError:
        return False
    probe.release()
    return False
