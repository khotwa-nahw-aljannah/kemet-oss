"""تنفيذ التاسكات: خطوات، تحقق، وصدق في النتيجة.

الفكرة إن «تم» تبقى حقيقة مش أمل. كل خطوة ليها فعل وليها **تحقق**:
- مفيش خطوة بتتعد ناجحة من غير تحقق، ولو مفيش تحقق أصلاً بنقول كده
  بدل ما نفترض النجاح.
- أول خطوة تفشل بتوقف الباقي، والتاسك بيبقى `blocked` بسببه.
- الخطوة اللي أثرها اتحقق قبل كده مبتتنفذش تاني (مفيش تنفيذ مكرر).
- `dry_run` بيوري الخطة من غير ما يلمس حاجة.
- التقرير بيقول اللي اتنفذ واللي اتفشل واللي ماتنفذش — من غير تجميل.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from .tasks import TaskError, TaskStore


@dataclass(frozen=True)
class Step:
    key: str
    action: str
    params: dict = field(default_factory=dict)
    description: str = ""
    max_attempts: int = 1
    idempotent: bool = True


@dataclass
class StepResult:
    key: str
    ok: bool
    detail: str = ""
    attempts: int = 1
    skipped: bool = False


@dataclass
class RunReport:
    task_id: str = ""
    done: bool = False
    results: list[StepResult] = field(default_factory=list)
    stopped_at: str = ""
    reason: str = ""
    dry_run: bool = False

    @property
    def ran(self) -> list[StepResult]:
        return [r for r in self.results if not r.skipped]

    @property
    def skipped(self) -> list[StepResult]:
        return [r for r in self.results if r.skipped]

    @property
    def failed(self) -> list[StepResult]:
        return [r for r in self.results if not r.ok and not r.skipped]

    def line(self) -> str:
        """سطر واحد للمستخدم: بيقول الحقيقة بس."""
        if self.dry_run:
            return f"خطة من {len(self.results)} خطوة — مفيش حاجة اتنفذت."
        if self.done:
            return f"خلص: {len(self.ran)} خطوة، كلها متحققة."
        if self.stopped_at:
            return f"وقفت عند «{self.stopped_at}»: {self.reason}. اللي بعده ماتنفذش."
        return f"مكتملش: {self.reason}."


class Executor:
    """بينفذ خطوات على أدوات مسجّلة، وكل خطوة ليها تحقق."""

    def __init__(self, tools: dict | None = None, verifiers: dict | None = None,
                 store: TaskStore | None = None, done_checks: dict | None = None) -> None:
        self.tools = dict(tools or {})
        self.verifiers = dict(verifiers or {})
        self.done_checks = dict(done_checks or {})
        self.store = store

    # -- registry ---------------------------------------------------------
    def register(self, action: str, tool, verifier=None, is_done=None) -> None:
        self.tools[action] = tool
        if verifier is not None:
            self.verifiers[action] = verifier
        if is_done is not None:
            self.done_checks[action] = is_done

    def has_verifier(self, action: str) -> bool:
        return action in self.verifiers

    # -- execution --------------------------------------------------------
    def run(self, task_id: str, steps: list[Step], *, dry_run: bool = False) -> RunReport:
        report = RunReport(task_id=task_id, dry_run=dry_run)
        if dry_run:
            for step in steps:
                report.results.append(StepResult(step.key, True, "خطة", skipped=True))
            return report

        if self.store is not None and task_id:
            try:
                status = self.store.get(task_id).status
                if status in ("done", "dropped"):
                    report.results.append(StepResult("task", False, f"المهمة {status} خلاص"))
                    report.stopped_at = "task"
                    report.reason = f"المهمة في حالة {status} — مش هعيدها"
                    return report
                if status in ("new", "blocked"):
                    self.store.update_status(task_id, "active")
            except TaskError as exc:
                report.reason = f"تعذّر تجهيز المهمة: {exc}"

        for step in steps:
            if step.action not in self.tools:
                report.results.append(StepResult(step.key, False, f"مفيش أداة اسمها {step.action}"))
                self._stop(report, step, "مفيش أداة")
                return report

            verifier = self.verifiers.get(step.action)
            if step.idempotent and self._already_done(step):
                report.results.append(StepResult(step.key, True, "كان خلص قبل كده", skipped=True))
                continue

            # خطوة مش idempotent بتتنفذ مرة واحدة بس: إعادة المحاولة عليها
            # ممكن تعمل الحاجة مرتين لو المرة الأولى نجحت والتحقق رفض.
            attempts_allowed = max(1, step.max_attempts) if step.idempotent else 1
            attempts = 0
            last_detail = ""
            while attempts < attempts_allowed:
                attempts += 1
                try:
                    outcome = self.tools[step.action](**step.params)
                except Exception as exc:  # الأداة ممكن ترمي أي حاجة
                    last_detail = f"{type(exc).__name__}: {exc}"
                    continue
                if verifier is None:
                    last_detail = "اتنفذت، بس مفيش تحقق — مش بقول إنها نجحت"
                    report.results.append(StepResult(step.key, False, last_detail, attempts))
                    self._stop(report, step, "مفيش تحقق للخطوة")
                    return report
                try:
                    verified = bool(verifier(outcome))
                except Exception as exc:  # noqa: BLE001 — الفاحص ممكن يقع
                    last_detail = f"الفاحص وقع: {type(exc).__name__}"
                    continue
                if verified:
                    report.results.append(StepResult(step.key, True, str(outcome)[:200], attempts))
                    last_detail = ""
                    break
                last_detail = f"التحقق رفض النتيجة: {str(outcome)[:120]}"
            else:
                report.results.append(StepResult(step.key, False, last_detail, attempts))
                self._stop(report, step, last_detail)
                return report

        report.done = True
        if self.store is not None and task_id:
            try:
                self.store.update_status(task_id, "done")
                self.store.add_note(task_id, report.line())
            except TaskError as exc:
                # الحالة مااتغيّرتش: لازم يتقال، مش يتبلع.
                report.done = False
                report.reason = f"المهمة خلصت بس الحالة ماتسجلتش: {exc}"
        return report

    def _already_done(self, step: Step) -> bool:
        """أثر الخطوة موجود بالفعل؟ بنسأل فاحص مخصص، مش بنفترض."""
        check = self.done_checks.get(step.action)
        if check is None:
            return False
        try:
            return bool(check())
        except Exception:
            return False

    def _stop(self, report: RunReport, step: Step, reason: str) -> None:
        report.stopped_at = step.key
        report.reason = reason
        if self.store is not None and report.task_id:
            try:
                task = self.store.get(report.task_id)
                if task.status == "active":
                    self.store.update_status(report.task_id, "blocked")
                self.store.add_note(report.task_id, f"وقفت عند {step.key}: {reason}")
            except TaskError:
                pass


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def plan_from_lines(lines: list[str], action: str) -> list[Step]:
    """خطة سريعة من سطور نصية، كل سطر خطوة."""
    return [Step(key=f"step-{i+1}", action=action, params={"line": line.strip()},
                 description=line.strip())
            for i, line in enumerate(lines) if line and line.strip()]
