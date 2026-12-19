"""جدولة في الخلفية: مهمة بميعاد، طابور للجهاز المقفول، واستئناف.

المهمة بتتصنّف (جهاز/سيرفر). مهام السيرفر بتتنفذ والجهاز مقفول. مهام الجهاز
بتستنى في الطابور، ولو الجهاز اتقفل في نصها بتحفظ آخر خطوة متحققة وترجع منها،
وبيقول لصاحب الحساب إنها اتأخرت.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import server_runtime, task_class


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Job:
    text: str
    due_at: str = ""
    kind: str = ""
    status: str = "queued"          # queued | running | paused | done | failed
    steps: list[str] = field(default_factory=list)
    verified: list[str] = field(default_factory=list)
    audit: list[str] = field(default_factory=list)
    late: bool = False
    attempts: int = 0

    def __post_init__(self) -> None:
        if not self.kind:
            self.kind = task_class.classify(self.text).kind

    @property
    def needs_device(self) -> bool:
        return self.kind == "device"

    def due(self, now: datetime | None = None) -> bool:
        if not self.due_at:
            return True
        now = now or _now()
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        try:
            when = datetime.fromisoformat(self.due_at)
        except ValueError:
            return False          # ميعاد غلط = مش مستحقة، مش تتنفذ فورًا
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return when <= now

    def next_step(self) -> str | None:
        for step in self.steps:
            if step not in self.verified:
                return step
        return None


class Scheduler:
    def __init__(self, *, execute=None) -> None:
        self.jobs: list[Job] = []
        self.execute = execute          # callable(job, step) -> bool
        self.max_attempts = 3

    def add(self, text: str, *, due_at: str = "", steps: list[str] | None = None) -> Job:
        if due_at:
            try:
                datetime.fromisoformat(due_at)
            except ValueError as exc:
                raise ValueError(f"ميعاد مش صالح: {due_at}") from exc
        job = Job(text=text, due_at=due_at, steps=list(steps or []))
        self.jobs.append(job)
        return job

    def tick(self, *, device_online: bool, now: datetime | None = None) -> list[Job]:
        """بينفّذ المستحق: سيرفر دايمًا، وجهاز لو مفتوح."""
        ran: list[Job] = []
        for job in self.jobs:
            if job.status not in ("queued", "paused"):
                continue
            if not job.due(now):
                continue
            if job.needs_device and not device_online:
                job.late = job.late or bool(job.due_at)
                continue
            job.status = "running"
            while True:
                step = job.next_step()
                if step is None:
                    job.status = "done"
                    break
                if self.execute is None:
                    job.status = "paused"
                    job.audit.append("مفيش دالة تنفيذ — مش هعتبرها خلصت")
                    break
                try:
                    ok = bool(self.execute(job, step))
                except Exception as exc:  # noqa: BLE001 — مهمة واحدة مش هتوقف الدفعة
                    job.attempts += 1
                    job.status = "failed" if job.attempts >= self.max_attempts else "paused"
                    job.audit.append(f"{step}: وقع ({type(exc).__name__})")
                    break
                if not ok:
                    job.attempts += 1
                    job.status = "failed" if job.attempts >= self.max_attempts else "paused"
                    break
                job.verified.append(step)
                job.audit.append(f"{step}: تم")
            ran.append(job)
        return ran

    def pause_device_jobs(self) -> list[Job]:
        paused = []
        for job in self.jobs:
            if job.status == "running" and job.needs_device:
                job.status = "paused"
                paused.append(job)
        return paused

    def notices(self) -> list[str]:
        out = []
        for job in self.jobs:
            if job.status == "paused":
                last = job.verified[-1] if job.verified else "البداية"
                out.append(f"«{job.text[:40]}» اتأخرت — هرجع من {last}")
            elif job.late and job.status == "queued":
                out.append(f"«{job.text[:40]}» مستنية الجهاز يفتح")
        return out

    def to_telegram(self, job: Job) -> str:
        """تقرير النتيجة اللي بيتبعت على تيليجرام."""
        head = {"done": "خلصت", "paused": "وقفت مؤقتًا", "failed": "فشلت",
                "running": "شغالة", "queued": "في الطابور"}[job.status]
        body = " | ".join(job.audit[-5:]) if job.audit else "لسه مفيش خطوات"
        return f"{head}: {job.text[:60]}\n{body}"


def limits() -> dict[str, str]:
    return {
        "server_jobs": "مهام السيرفر بتتنفذ والجهاز مقفول.",
        "device_jobs": "مهام الجهاز بتستنى وتستأنف من آخر خطوة متحققة.",
        "late": "المهمة المتأخرة بتقول إنها اتأخرت وليه.",
    }
