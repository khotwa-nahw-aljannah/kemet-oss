"""التشغيل ٢٤ ساعة: مهام على السيرفر، وسجل لكل خطوة، واستئناف من آخر خطوة متحققة.

القواعد:
- مهام السيرفر بتشتغل والجهاز مقفول.
- مهام الجهاز بتستنى، ولو الجهاز اتقفل في نصها بتتحفظ نقطة توقف وترجع من
  آخر خطوة **متحققة**، مش من الأول.
- كل خطوة ليها سجل: إيه اللي اتقرا وإيه اللي اتعمل.
- رسالة الموديل بتتمسح بعد الرد؛ السجل والبيانات المشفّرة بيفضلوا.
- الملفات الثقيلة (صور/مستندات) بتفضل على الجهاز، والسيرفر بياخد المطلوب بس.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import privacy, task_class


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class AuditEntry:
    step: str
    action: str
    read: str = ""
    did: str = ""
    at: str = field(default_factory=_now)

    def line(self) -> str:
        parts = [f"{self.step}: {self.action}"]
        if self.read:
            parts.append(f"قريت {self.read}")
        if self.did:
            parts.append(f"عملت {self.did}")
        return " — ".join(parts)


@dataclass
class Job:
    text: str
    id: str = field(default_factory=lambda: "job-" + uuid.uuid4().hex[:10])
    label: str = ""                # آخر ٦٠ حرف للعرض بس، وبيتمسح مع النص
    kind: str = ""                 # device | server
    status: str = "queued"         # queued | running | paused | done | failed
    verified_steps: list[str] = field(default_factory=list)
    audit: list[AuditEntry] = field(default_factory=list)
    last_model_reply: str = ""
    heavy_files: list[str] = field(default_factory=list)
    note: str = ""
    attempts: int = 0

    def __post_init__(self) -> None:
        if not self.label:
            self.label = (self.text or "")[:60]
        if not self.kind:
            self.kind = task_class.classify(self.text).kind

    @property
    def needs_device(self) -> bool:
        return self.kind == "device"

    def announce(self) -> str:
        return task_class.classify(self.text).announce()

    def record(self, step: str, action: str, *, read: str = "", did: str = "") -> None:
        self.audit.append(AuditEntry(step, action, read, did))

    def forget(self) -> None:
        """بعد ما تخلص: النص والمقروء بيتمسحوا، ويفضل السجل بلا محتوى."""
        self.text = ""
        self.label = ""
        self.last_model_reply = ""
        for entry in self.audit:
            entry.read = ""
        self.heavy_files = []

    def report(self) -> str:
        head = {"done": "خلصت", "paused": "وقفت مؤقتًا",
                "failed": "فشلت", "running": "شغالة", "queued": "في الطابور"}[self.status]
        lines = [f"{head}: {self.label or self.kind or 'مهمة'}"]
        lines += [f"  • {entry.line()}" for entry in self.audit[-6:]]
        return "\n".join(lines)


class Runner:
    """بيدير الطابور: سيرفر دلوقتي، وجهاز لما يفتح."""

    def __init__(self, execute=None, *, executor=None, path: str | None = None,
                 key: bytes | None = None) -> None:
        if execute is None and executor is None:
            raise ValueError("Runner محتاج دالة تنفيذ أو Executor — من غيرهم مفيش تحقق")
        self.executor = executor          # نفس محرّك التنفيذ: تحقق واحد للكل
        self.jobs: list[Job] = []
        self.execute = execute            # callable(job, step) -> bool (متحقق؟)
        self.max_attempts = 3
        self.path = path
        self._key = key
        self._db: sqlite3.Connection | None = None
        if path:
            if not key or len(key) != 32:
                raise ValueError("الاستئناف بعد القفل محتاج مفتاح ٣٢ بايت")
            self._db = sqlite3.connect(path)
            self._db.row_factory = sqlite3.Row
            self._db.execute(
                """CREATE TABLE IF NOT EXISTS runtime_jobs (
                    id TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL,
                    verified TEXT NOT NULL, note TEXT NOT NULL, sealed BLOB)"""
            )
            self._db.commit()
            self._load()

    # ------------------------------------------------------ الاستئناف
    def _load(self) -> None:
        assert self._db is not None and self._key is not None
        for row in self._db.execute(
                "SELECT id, kind, status, verified, note, sealed FROM runtime_jobs"):
            text = privacy.open_sealed(self._key, row["sealed"],
                                       aad=row["id"].encode("utf-8")).decode("utf-8")
            # المعرّف لازم يرجع زي ما هو: من غيره المهمة بعد إعادة التشغيل
            # بتاخد معرّف جديد، وأي متابعة بالمعرّف القديم تضيع.
            job = Job(id=row["id"], text=text, kind=row["kind"], status=row["status"],
                      verified_steps=list(json.loads(row["verified"]) or []),
                      note=row["note"])
            self.jobs.append(job)

    def _save(self, job: Job) -> None:
        if self._db is None or self._key is None:
            return
        sealed = privacy.seal(self._key, (job.text or "").encode("utf-8"),
                              aad=job.id.encode("utf-8"))
        self._db.execute(
            "INSERT OR REPLACE INTO runtime_jobs (id,kind,status,verified,note,sealed)"
            " VALUES (?,?,?,?,?,?)",
            (job.id, job.kind, job.status, json.dumps(job.verified_steps),
             job.note, sealed),
        )
        self._db.commit()

    def add(self, text: str) -> Job:
        job = Job(text)
        self.jobs.append(job)
        self._save(job)
        return job

    def _run_step(self, job: Job, step: str) -> bool:
        """خطوة واحدة: عن طريق Executor لو موجود، وإلا الدالة المباشرة."""
        if self.executor is not None:
            from . import executor as executor_mod

            report = self.executor.run(
                f"{job.id}:{step}",
                [executor_mod.Step(key=step, action=step, params={})],
            )
            return bool(report.done)
        return bool(self.execute(job, step))

    def cleanup(self) -> int:
        """المهام المنتهية بتتشال من الذاكرة (وسجلها محفوظ لو فيه قاعدة)."""
        before = len(self.jobs)
        self.jobs = [job for job in self.jobs if job.status not in ("done", "failed")]
        return before - len(self.jobs)

    def pending(self, *, device_online: bool) -> list[Job]:
        out = []
        for job in self.jobs:
            if job.status not in ("queued", "paused"):
                continue
            if job.needs_device and not device_online:
                continue
            out.append(job)
        return out

    def run_once(self, *, device_online: bool, steps: list[str]) -> list[Job]:
        if not steps:
            raise ValueError("مفيش خطوات — مش هعتبر مهمة خلصت من غير خطوة واحدة")
        finished = []
        for job in self.pending(device_online=device_online):
            job.status = "running"
            for step in steps:
                if step in job.verified_steps:
                    continue
                try:
                    ok = self._run_step(job, step)
                except Exception as exc:  # noqa: BLE001 — التنفيذ ممكن يقع
                    job.attempts += 1
                    job.status = "failed" if job.attempts >= self.max_attempts else "paused"
                    job.note = f"التنفيذ وقع: {type(exc).__name__}"
                    job.record(step, "فشل", read="")
                    self._save(job)
                    break
                if not ok:
                    job.status = "paused"
                    job.note = "الخطوة ماريحتش تتحقق — هرجع لها من هنا"
                    self._save(job)
                    break
                job.verified_steps.append(step)
                job.record(step, "تنفيذ", did=step)
                self._save(job)
            else:
                job.status = "done"
                job.forget()
            self._save(job)
            finished.append(job)
        return finished

    def pause_for_offline_device(self) -> list[Job]:
        paused = []
        for job in self.jobs:
            if job.status == "running" and job.needs_device:
                job.status = "paused"
                job.note = "الجهاز اتقفل — هرجع من آخر خطوة متحققة"
                self._save(job)
                paused.append(job)
        return paused

    def resume_notes(self) -> list[str]:
        return [f"{job.kind or 'مهمة'}: راجع من {job.verified_steps[-1] if job.verified_steps else 'البداية'}"
                for job in self.jobs if job.status == "paused"]


def purge_model_reply(job: Job) -> None:
    """بعد الرد: نص الموديل يتمسح، والسجل بيفضل."""
    job.last_model_reply = ""


def what_to_send(job: Job, *, file_text: str = "", query: str = "") -> dict:
    """الملفات الثقيلة بتفضل على الجهاز؛ السيرفر بياخد المقتطف المطلوب بس."""
    snippet = ""
    if file_text and query:
        from . import server_privacy

        snippet = server_privacy.snippet_for_server(file_text, query=query)
    return {
        "send": [{"task_text": job.text, "snippet": snippet}] if snippet else [],
        "keep_on_device": list(job.heavy_files),
        "note": ("الصور والمستندات مش بتطلع من الجهاز؛ بيتبعت المقتطف المطلوب بس"
                 if snippet else "مفيش مقتطف مطلوب — مفيش ملف بيطلع من الجهاز"),
    }


def limits() -> dict[str, str]:
    return {
        "server_runs": "مهام السيرفر بتشتغل والجهاز مقفول.",
        "device_tasks": "مهام الجهاز محتاجة الجهاز مفتوح، وبتستأنف من آخر خطوة متحققة.",
        "at_rest": "البيانات مشفّرة على السيرفر، والفك لحظة تنفيذ المهمة بس.",
        "retention": "بعد ما المهمة تخلص، نصها والمقروء بيتمسحوا، ويفضل السجل بلا محتوى.",
        "heavy_files": "الصور والمستندات بتفضل على الجهاز.",
    }
