"""التحكم المحلي في جهاز صاحب الحساب: ماوس وكيبورد وشاشة، بحدود واضحة.

ده العقل اللي تطبيق الويندوز بيستخدمه. التشغيل الحقيقي (pyautogui + mss)
بيتحط من بره، فالقواعد نفسها هي اللي بتتختبر.

القواعد:
- سقف خطوات لكل مهمة.
- إيقاف فوري: أي إشارة إيقاف بتتفحص قبل كل خطوة (زرار أو Esc).
- الخطوة الحسّاسة (دفع/إرسال/حذف/تسجيل دخول) مش بتتنفذ غير بموافقة صريحة
  على نفس الخطوة، ولو الموافقة مش موجودة بنقف ونقول.
- صورة للشاشة بعد كل خطوة، وكل خطوة بتتسجل في الشات.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

SENSITIVE_WORDS = (
    "pay", "checkout", "buy", "order", "send", "submit", "delete", "remove",
    "transfer", "password", "sign in", "login",
    "ادفع", "اشتري", "ابعت", "ارسل", "أرسل", "احذف", "امسح", "سجل دخول",
    "كلمة السر", "تحويل",
)


@dataclass(frozen=True)
class Step:
    kind: str                    # move | click | type | key | scroll | screenshot
    x: int = 0
    y: int = 0
    text: str = ""
    key: str = ""
    dy: int = 0
    note: str = ""
    sensitive: bool = False

    @property
    def ident(self) -> str:
        return f"{self.kind}:{self.x},{self.y}:{self.text or self.key or self.dy}"

    def describe(self) -> str:
        if self.kind == "move":
            return f"حرّك الماوس لـ({self.x}, {self.y})"
        if self.kind == "click":
            tail = f" — {self.note}" if self.note else ""
            return f"اضغط في ({self.x}, {self.y}){tail}"
        if self.kind == "type":
            tail = f" — {self.note}" if self.note else ""
            return f"اكتب: {self.text[:40]}{tail}"
        if self.kind == "key":
            return f"اضغط {self.key}"
        if self.kind == "scroll":
            return f"مرّر {self.dy}"
        return "صورة للشاشة"


@dataclass(frozen=True)
class Policy:
    max_steps: int = 10
    screen_size: tuple[int, int] = (1920, 1080)


DEFAULT_POLICY = Policy()


def looks_sensitive(step: Step) -> bool:
    """الخطوة الحسّاسة: معلّمة كده، أو كلامها فيه فعل خطر."""
    if step.sensitive:
        return True
    blob = f"{step.text} {step.note}".lower()
    return any(word in blob for word in SENSITIVE_WORDS)


@dataclass
class StepLog:
    index: int
    action: str
    status: str                 # ok | failed | needs_approval | stopped
    note: str = ""
    screenshot: bytes = b""
    screenshot_path: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "ok"


@dataclass
class RunResult:
    steps: list[StepLog] = field(default_factory=list)
    stopped: str = ""
    reason: str = ""
    pending_approval: str = ""

    @property
    def ok(self) -> bool:
        return not self.stopped and all(s.ok for s in self.steps)

    def line(self) -> str:
        if self.pending_approval:
            return f"مستني موافقتك على: {self.pending_approval}"
        if self.stopped == "cap":
            return f"وقفت عند سقف الخطوات ({len(self.steps)})."
        if self.stopped == "panic":
            return "وقفت فورًا."
        if self.stopped == "failed":
            return f"وقفت عند الخطوة {len(self.steps)}: {self.reason}."
        return f"خلصت {len(self.steps)} خطوة، وكل خطوة معاها صورة."


class DesktopAgent:
    def __init__(self, driver, policy: Policy = DEFAULT_POLICY, out_dir: str = "") -> None:
        self.driver = driver
        self.policy = policy
        self.out_dir = out_dir
        self._panic = False

    # -- الإيقاف الفوري ---------------------------------------------------
    def panic(self) -> None:
        self._panic = True

    @property
    def panicked(self) -> bool:
        return self._panic

    def reset(self) -> None:
        """يفك الإيقاف لما المستخدم يبدأ مهمة جديدة بنفسه."""
        self._panic = False

    # -- التنفيذ ----------------------------------------------------------
    def run(self, steps: list[Step], approvals: set[str] | None = None,
            on_step=None, should_stop=None) -> RunResult:
        approvals = set(approvals or ())
        result = RunResult()
        for index, step in enumerate(steps, start=1):
            if self._panic or (should_stop is not None and should_stop()):
                result.stopped = "panic"
                return result
            if len([s for s in result.steps if s.ok]) >= self.policy.max_steps:
                result.stopped = "cap"
                return result
            if looks_sensitive(step) and step.ident not in approvals:
                result.pending_approval = step.describe()
                result.steps.append(StepLog(index, step.kind, "needs_approval",
                                            "محتاج موافقة قبل التنفيذ"))
                return result
            try:
                self._act(step)
            except Exception as exc:
                result.stopped = "failed"
                result.reason = f"{type(exc).__name__}: {exc}"
                log = StepLog(index, step.kind, "failed", result.reason)
                self._snap(index, log)
                result.steps.append(log)
                return result
            log = StepLog(index, step.kind, "ok", step.note)
            self._snap(index, log)
            result.steps.append(log)
            if on_step is not None:
                on_step(log)
        return result

    def _act(self, step: Step) -> None:
        width, height = self.policy.screen_size
        if not (0 <= step.x <= width and 0 <= step.y <= height) and step.kind in ("move", "click"):
            raise ValueError(f"إحداثيات بره الشاشة: ({step.x}, {step.y})")
        if step.kind == "move":
            self.driver.move(step.x, step.y)
        elif step.kind == "click":
            self.driver.click(step.x, step.y)
        elif step.kind == "type":
            self.driver.type(step.text)
        elif step.kind == "key":
            self.driver.key(step.key)
        elif step.kind == "scroll":
            self.driver.scroll(step.dy)
        else:
            self.driver.screenshot()

    def _snap(self, index: int, log: StepLog) -> None:
        try:
            data = self.driver.screenshot()
        except Exception:
            return
        log.screenshot = data or b""
        if data and self.out_dir:
            os.makedirs(self.out_dir, exist_ok=True)
            path = os.path.join(self.out_dir, f"desk-{index:02d}.png")
            with open(path, "wb") as fh:
                fh.write(data)
            log.screenshot_path = path


class PyAutoGUIDriver:
    """المشغّل الحقيقي على ويندوز. بيقول بصراحة لو المكتبة مش موجودة."""

    def __init__(self) -> None:
        try:
            import pyautogui  # noqa: F401
            import mss  # noqa: F401
        except Exception as exc:  # pragma: no cover - depends on the machine
            raise RuntimeError(
                "محتاج pyautogui وmss: pip install pyautogui mss pillow"
            ) from exc
        import pyautogui

        pyautogui.FAILSAFE = True   # تحريك الماوس للكورنر = إيقاف فوري
        pyautogui.PAUSE = 0.05
        self._gui = pyautogui
        self._mss = __import__("mss").mss()

    def move(self, x: int, y: int) -> None:
        self._gui.moveTo(x, y, duration=0.15)

    def click(self, x: int, y: int) -> None:
        self._gui.click(x, y)

    def type(self, text: str) -> None:
        self._gui.write(text, interval=0.02)

    def key(self, name: str) -> None:
        self._gui.press(name)

    def scroll(self, dy: int) -> None:
        self._gui.scroll(dy)

    def screenshot(self) -> bytes:
        from io import BytesIO

        from PIL import Image

        monitor = self._mss.monitors[1]
        shot = self._mss.grab(monitor)
        img = Image.frombytes("RGB", shot.size, shot.rgb)
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()


ALLOWED_KINDS = ("move", "click", "type", "key", "scroll", "screenshot")


def plan_from_json(payload, *, max_steps: int = 10) -> list[Step]:
    """خطة جاية من السيرفر تتحوّل لخطوات، وأي حاجة مش مفهومة بتترفض."""
    if not isinstance(payload, (list, tuple)):
        raise ValueError("الخطة لازم تكون قايمة خطوات")
    steps: list[Step] = []
    for index, raw in enumerate(list(payload)[:max_steps], start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"الخطوة {index} مش قاموس")
        kind = str(raw.get("kind", "")).strip().lower()
        if kind not in ALLOWED_KINDS:
            raise ValueError(f"نوع خطوة مش معروف: {kind!r}")
        try:
            x = int(raw.get("x", 0) or 0)
            y = int(raw.get("y", 0) or 0)
            dy = int(raw.get("dy", 0) or 0)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"إحداثيات مش رقم في الخطوة {index}") from exc
        steps.append(Step(
            kind=kind, x=x, y=y, dy=dy,
            text=str(raw.get("text", "") or "")[:500],
            key=str(raw.get("key", "") or "")[:40],
            note=str(raw.get("note", "") or "")[:200],
            sensitive=bool(raw.get("sensitive", False)),
        ))
    return steps
