"""وكيل متصفح: خطوات محدودة، صورة بعد كل خطوة، وممنوع يدفع أو يبعت من غير موافقة.

الوحدة دي هي العقل والحماية. التشغيل الحقيقي بيتحط من بره (Playwright)،
فكل الاختبارات بتشتغل على مشغّل وهمي، والقواعد نفسها هي اللي متجرّبة.

ثلاث قواعد مش قابلة للتجاوز:
١. سقف خطوات — لو خلص العدد، بيقف ويقول وقف ليه.
٢. زرار إيقاف فوري — أي إشارة إيقاف بتتفحص قبل كل خطوة.
٣. أي فعل فيه دفع/إرسال/حذف/تسجيل دخول = **موافقة صاحب الحساب**، ومش
   بيتنفذ قبلها. مفيش «مرة واحدة بس» ولا استثناء.
"""
from __future__ import annotations

import os
import re
import time
import ipaddress
from dataclasses import dataclass, field
from urllib.parse import urlsplit

# كلمات الفعل اللي محتاجة موافقة صريحة قبل التنفيذ.
NEEDS_APPROVAL = (
    "pay", "checkout", "buy", "purchase", "order", "subscribe", "donate",
    "send", "submit", "post", "publish", "delete", "remove", "transfer",
    "sign in", "log in", "login", "password", "card", "cvv",
    "ادفع", "اشتري", "اشترى", "احجز", "ابعت", "ارسل", "أرسل", "احذف",
    "امسح", "سجل دخول", "سجّل دخول", "كلمة السر", "فيزا", "تحويل",
)

# click وtype مش آمنين: زرار «متابعة» في صفحة دفع هو دفع، حتى لو نصه مافيهوش
# كلمة خطر. الفعل اللي مش آمن محتاج موافقة، مش الكلمة بس.
SAFE_ACTIONS = ("goto", "read", "scroll", "screenshot", "extract")

# أفعال الفعل نفسه: الضغط على واحد من دول دفع/إرسال/حذف بغض النظر عن الكلام.
DANGEROUS_TARGETS = ("submit", "checkout", "pay", "confirm", "purchase", "buy",
                     "delete", "remove", "send", "publish", "transfer",
                     "إرسال", "ارسال", "تأكيد", "تاكيد", "دفع", "حذف")


@dataclass(frozen=True)
class Step:
    action: str                  # goto | click | type | scroll | read | screenshot
    target: str = ""             # URL أو selector
    text: str = ""               # للنص المكتوب
    note: str = ""

    def describe(self) -> str:
        if self.action == "goto":
            return f"افتح {self.target}"
        if self.action == "click":
            return f"اضغط على {self.target}"
        if self.action == "type":
            return f"اكتب في {self.target}"
        if self.action == "scroll":
            return f"انزل {self.target or 'شاشة'}"
        if self.action == "read":
            return "اقرأ الصفحة"
        return f"صورة للشاشة"


@dataclass(frozen=True)
class Policy:
    max_steps: int = 8
    # d14-15: السويتش لوحده مابيفتحش البوابة. لازم اسم الفعل يكون في
    # `allow_actions` كمان، وكلمات الخطر (دفع/إرسال/حذف) ماتتخطاش أبدًا.
    allow_actions_needing_approval: bool = False
    allow_actions: tuple[str, ...] = ()
    blocked_domains: tuple[str, ...] = ()
    step_pause_seconds: float = 0.0


DEFAULT_POLICY = Policy()


@dataclass
class StepLog:
    index: int
    action: str
    status: str                  # ok | failed | stopped | needs_approval | skipped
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
    needs_approval_for: str = ""

    @property
    def ok(self) -> bool:
        return not self.stopped and all(s.ok for s in self.steps)

    def line(self) -> str:
        if self.needs_approval_for:
            return f"وقفت قبل «{self.needs_approval_for}»: محتاج موافقتك قبل أي دفع أو إرسال."
        if self.stopped == "cap":
            return f"وقفت عند سقف الخطوات ({len(self.steps)})."
        if self.stopped == "emergency":
            return "وقفت فورًا بناءً على طلبك."
        if self.stopped == "failed":
            return f"وقفت عند الخطوة {len(self.steps)}: {self.reason}."
        if self.stopped == "blocked":
            return f"الموقع ده مش مسموح: {self.reason}."
        return f"خلصت {len(self.steps)} خطوة، وكل خطوة معاها صورة."


def needs_approval(step: Step) -> str:
    """بيرجّع السبب لو الخطوة محتاجة موافقة، أو '' لو مسموحة.

    البوابة بتقفل على الفعل مش على الكلام: أي فعل مش في القايمة الآمنة
    محتاج موافقة، حتى لو مفيش ولا كلمة من كلمات الخطر في نصه.
    """
    # الكلمات بتتفحص لكل فعل، حتى الآمن: زرار «ادفع» جوه خطوة click برضه دفع.
    # d14-14: `note` شرح للعرض مش فعل، فملاحظة زي «متنساش متبعتش» مش بتوقف خطوة آمنة.
    blob = " ".join([step.action, step.target, step.text]).lower()
    for word in NEEDS_APPROVAL:
        if word in blob:
            return word
    if step.action in ("click", "type"):
        return f"«{step.action}» على عنصر مش متحقق: محتاج موافقة"
    if step.action in SAFE_ACTIONS:
        return ""
    return f"فعل مش في القايمة الآمنة: {step.action}"


BLOCKED_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal",
                 "169.254.169.254")


class HostLookupFailed(RuntimeError):
    """الاسم ماتحلّش: مشكلة شبكة أو مهلة — مش دليل إن العنوان ممنوع."""


DNS_LOOKUP_TIMEOUT = 2.0


def resolve_host(host: str, resolver=None, *, timeout: float = DNS_LOOKUP_TIMEOUT) -> list[str]:
    """عناوين الـIP اللي الاسم بيحل لها — عشان اسم بيودّي لجوّه الشبكة يترفض.

    d14-12: الحل بيحصل في خيط منفصل بمهلة قصيرة، فالـevent loop مابيتعلّقش لو
    الـDNS بطيء أو واقع، والفشل بيرفع `HostLookupFailed` بدل ما يرجّع [] عشان
    «مش بيتحل» ماتتخلطش بـ«ممنوع».
    """
    if not host:
        return []
    try:
        ipaddress.ip_address(host)
        return [host]          # IP حرفي: مفيش حل
    except ValueError:
        pass
    import socket
    import threading

    lookup = resolver or socket.getaddrinfo
    box: dict = {}

    def work() -> None:
        try:
            box["infos"] = lookup(host, None)
        except Exception as exc:  # noqa: BLE001
            box["error"] = exc

    worker = threading.Thread(target=work, name="kemet-dns", daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise HostLookupFailed(f"الاسم ماتحلّش في {timeout:g} ثانية: {host}")
    if "error" in box:
        raise HostLookupFailed(f"الاسم مش بيتحل دلوقتي: {host}")
    addresses = []
    for info in box.get("infos") or []:
        try:
            addresses.append(str(info[4][0]))
        except (IndexError, TypeError):
            continue
    if not addresses:
        raise HostLookupFailed(f"الاسم مش بيتحل دلوقتي: {host}")
    return addresses


def _bad_ip(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return True
    return (parsed.is_private or parsed.is_loopback or parsed.is_link_local
            or parsed.is_reserved or parsed.is_multicast or parsed.is_unspecified)


def safe_url(url: str, *, resolver=None) -> tuple[bool, str]:
    """رفض العناوين اللي بتودّي جوّه الشبكة: localhost، IP داخلي، أو بيانات في الرابط."""
    raw = (url or "").strip()
    if not raw:
        return False, "مفيش عنوان"
    parsed = urlsplit(raw)
    if parsed.scheme not in ("http", "https"):
        return False, f"بروتوكول مرفوض: {parsed.scheme or 'مفيش'}"
    if parsed.username or parsed.password:
        return False, "الرابط فيه اسم مستخدم أو كلمة سر"
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        return False, "مفيش اسم موقع"
    if host in BLOCKED_HOSTS or host.endswith(".local") or host.endswith(".internal"):
        return False, f"عنوان داخلي: {host}"
    try:
        ipaddress.ip_address(host)
    except ValueError:
        try:
            addresses = resolve_host(host, resolver)
        except HostLookupFailed as exc:
            # مش حجب: مشكلة شبكة أو مهلة. الرسالة بتقول كده صريح.
            return False, f"{exc} — دي مشكلة شبكة مش حجب، جرّب تاني"
        for address in addresses:
            if _bad_ip(address):
                return False, f"الاسم بيودّي لعنوان داخلي: {host} → {address}"
        return True, ""
    if _bad_ip(host):
        return False, f"IP داخلي: {host}"
    return True, ""


def _host(url: str) -> str:
    return (urlsplit(url or "").hostname or "").lower().rstrip(".")


def blocked_domain(url: str, policy: Policy) -> str:
    """اسم النطاق المحجوب اللي الرابط بيخصه فعلًا، مش نص جوه الرابط."""
    host = _host(url)
    if not host:
        return ""
    for bad in policy.blocked_domains:
        name = (bad or "").strip().lower().lstrip(".")
        if not name:
            continue
        if host == name or host.endswith("." + name):
            return name
    return ""


def domain_allowed(url: str, policy: Policy, *, resolver=None) -> bool:
    ok, _why = safe_url(url, resolver=resolver)
    if not ok:
        return False
    return not blocked_domain(url, policy)


class Agent:
    """بيدير الخطوات على مشغّل (driver) فيه: goto/click/type/scroll/screenshot/text."""

    def __init__(self, driver, policy: Policy = DEFAULT_POLICY, out_dir: str = "",
                 resolver=None) -> None:
        self.driver = driver
        self.policy = policy
        self.out_dir = out_dir
        self.resolver = resolver
        self.stopped = False

    def stop(self) -> None:
        """إيقاف فوري: بيتفحص قبل كل خطوة."""
        self.stopped = True

    def _policy_allows(self, step: Step, reason: str) -> bool:
        """السماح المحدود: فعل مسمّى صريح، ومش كلمة خطر.

        d14-15: قبل كده `allow_actions_needing_approval` لوحده كان بيلغي
        البوابة لكل الخطوات — يعني click/type على صفحة دفع من غير موافقة.
        """
        if reason in NEEDS_APPROVAL:
            return False          # كلمة خطر: موافقة دايمًا، مهما كان السماح
        if not self.policy.allow_actions_needing_approval:
            return False
        return step.action in self.policy.allow_actions

    def run(self, steps: list[Step], on_step=None, should_stop=None) -> RunResult:
        result = RunResult()
        for index, step in enumerate(steps, start=1):
            if self.stopped or (should_stop is not None and should_stop()):
                result.stopped = "emergency"
                return result
            if len([s for s in result.steps if s.ok]) >= self.policy.max_steps:
                result.stopped = "cap"
                return result
            # العنوان الأول: عنوان مش آمن بيترفض قبل أي سؤال موافقة.
            if step.action == "goto" and not domain_allowed(
                    step.target, self.policy, resolver=self.resolver):
                result.stopped = "blocked"
                result.reason = step.target
                return result
            reason = needs_approval(step)
            if reason and not self._policy_allows(step, reason):
                result.stopped = "needs_approval"
                result.needs_approval_for = step.describe()
                result.steps.append(StepLog(index, step.action, "needs_approval",
                                            f"محتاج موافقة: {reason}"))
                return result

            try:
                self._act(step)
            except Exception as exc:  # المشغّل ممكن يرمي أي حاجة
                result.stopped = "failed"
                result.reason = f"{type(exc).__name__}: {exc}"
                result.steps.append(StepLog(index, step.action, "failed", result.reason))
                self._snap(index, result.steps[-1])
                return result

            # العنوان اللي وصلناه فعليًا: إعادة توجيه أو ضغط ممكن ينقلنا لمكان تاني.
            try:
                moved = self._landed_url()
            except LandedUrlUnavailable as exc:
                result.stopped = "blocked"
                result.reason = str(exc)
                result.steps.append(StepLog(index, step.action, "blocked", str(exc)))
                self._snap(index, result.steps[-1])
                return result
            if moved and not domain_allowed(moved, self.policy, resolver=self.resolver):
                result.stopped = "blocked"
                result.reason = moved
                result.steps.append(StepLog(index, step.action, "blocked",
                                            f"اتنقل لعنوان مرفوض: {moved}"))
                self._snap(index, result.steps[-1])
                return result

            log = StepLog(index, step.action, "ok", step.note)
            self._snap(index, log)
            result.steps.append(log)
            if on_step is not None:
                on_step(log)
            if self.policy.step_pause_seconds:
                time.sleep(self.policy.step_pause_seconds)
        return result

    def _landed_url(self) -> str:
        """العنوان الحالي من المشغّل.

        المشغّل اللي مالوش عنوان مقروء معناه إننا مش عارفين إحنا فين، وده
        مش أمان: بنقف بدل ما نفترض إن الصفحة في مكانها.
        """
        getter = getattr(self.driver, "current_url", None)
        if getter is None:
            raise LandedUrlUnavailable(
                "المشغّل مابيوضّحش العنوان الحالي، فمش هنفترض إن الصفحة في مكانها"
            )
        value = getter() if callable(getter) else getter
        return str(value or "")

    def _act(self, step: Step) -> None:
        if step.action == "goto":
            self.driver.goto(step.target)
        elif step.action == "click":
            self.driver.click(step.target)
        elif step.action == "type":
            self.driver.type(step.target, step.text)
        elif step.action == "scroll":
            self.driver.scroll(int(step.target or 600))
        elif step.action == "read":
            self.driver.text()
        else:
            self.driver.screenshot()

    def _snap(self, index: int, log: StepLog) -> None:
        """صورة بعد كل خطوة — دي اللي بتتبعت للمستخدم في الشات."""
        try:
            data = self.driver.screenshot()
        except Exception:
            return
        log.screenshot = data or b""
        if data and self.out_dir:
            # d14-6: صور صفحات مسجّل عليها دخول ممكن فيها بيانات شخصية،
            # فالمجلد 0700 والملف 0600 بدل ما يتكتب مفتوح على القرص.
            os.makedirs(self.out_dir, exist_ok=True)
            os.chmod(self.out_dir, 0o700)
            path = os.path.join(self.out_dir, f"step-{index:02d}.png")
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            os.chmod(path, 0o600)
            log.screenshot_path = path


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40] or "page"


class LandedUrlUnavailable(RuntimeError):
    """المشغّل مالوش عنوان حالي، فحماية التنقّل مش ممكن تتحقق."""


class PlaywrightDriver:
    """المشغّل الحقيقي. بيتحمّل عند أول استخدام، وبيقول بصراحة لو مش متسطّب."""

    def __init__(self, headless: bool = True, width: int = 1280, height: int = 800) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:  # pragma: no cover - depends on the machine
            raise RuntimeError(
                "Playwright مش متسطّب. سطّبه: pip install playwright && playwright install chromium"
            ) from exc
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(headless=headless)
        self.page = self.browser.new_page(viewport={"width": width, "height": height})

    def goto(self, url: str) -> None:
        self.page.goto(url, wait_until="domcontentloaded", timeout=30000)

    def click(self, selector: str) -> None:
        self.page.click(selector, timeout=10000)

    def type(self, selector: str, text: str) -> None:
        self.page.fill(selector, text, timeout=10000)

    def scroll(self, dy: int) -> None:
        self.page.mouse.wheel(0, dy)

    @property
    def current_url(self) -> str:
        """العنوان اللي الصفحة واقفة عليه دلوقتي (بعد أي تحويل)."""
        return str(self.page.url or "")

    def text(self) -> str:
        return self.page.inner_text("body")

    def screenshot(self) -> bytes:
        return self.page.screenshot(full_page=False)

    def close(self) -> None:
        try:
            self.browser.close()
            self._pw.stop()
        except Exception:
            pass
