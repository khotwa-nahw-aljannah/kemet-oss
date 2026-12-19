"""خزنة محلية: بيانات صاحب الحساب على أجهزته، والسيرفر بيشيل صندوق مقفول.

الفكرة:
- الخزنة ملف واحد مشفّر على الجهاز. المفتاح مشتق من عبارة استرداد بيعرفها
  هو بس — مفيش نسخة من العبارة على السيرفر ولا في الكود.
- الجهاز الجديد: بياخد نفس الصندوق المشفّر من السيرفر (أو ملف مستورد)،
  وبعبارة الاسترداد بيفكه. السيرفر مش قادر يفكه.
- الترحيل: أي بيانات قديمة على السيرفر بتتنقل للخزنة وتتمسح من السيرفر
  **بعد موافقة صريحة** على خطوة الحذف.
"""
from __future__ import annotations

import base64
import contextlib
import fcntl
import json
import os
import shutil
import tempfile
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from . import privacy

VAULT_VERSION = 1
KDF_N = 2 ** 15          # أقوى من الأول مع maxmem مناسب
KDF_MIN_N = 2 ** 14      # أقل قوة مقبولة من هيدر ملف جاي من برّه (منع تخفيض)
MAX_VAULT_BYTES = 8 * 1024 * 1024
KDF_MAXMEM = 64 * 1024 * 1024


class VaultError(RuntimeError):
    """رفض: عبارة غلط، ملف متلاعب فيه، أو موافقة ناقصة."""


def _generation_path(path: str) -> str:
    return path + ".gen"


def _last_generation(path: str) -> int:
    try:
        with open(_generation_path(path), "r", encoding="ascii") as fh:
            return int(fh.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def _remember_generation(path: str, generation: int) -> None:
    try:
        with open(_generation_path(path), "w", encoding="ascii") as fh:
            fh.write(str(generation))
            fh.flush()
            os.fsync(fh.fileno())
    except OSError:
        pass


def _at_epoch(item: dict) -> float:
    """وقت السجل كرقم. وقت في المستقبل بعيد بيتعامل كأنه أقدم (ساعة جهاز غلط)."""
    raw = str(item.get("at", "") or "")
    try:
        when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return float("-inf")
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    stamp = when.timestamp()
    if stamp > (datetime.now(timezone.utc) + timedelta(days=1)).timestamp():
        return float("-inf")
    return stamp


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


MIN_PASSPHRASE = 12


@contextlib.contextmanager
def _file_lock(path: str):
    """قفل بين العمليات: حفظان في نفس الوقت مش هيكتبوا في نفس الملف."""
    handle = open(path, "a+b")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()


def _kdf_n_from(meta: dict) -> int:
    """قوة الـKDF من الهيدر، بس مش أقل من الأرضية (تخفيضها بيسهّل التخمين)."""
    kdf = meta.get("kdf") or {}
    try:
        n = int(kdf.get("n", KDF_N))
    except (TypeError, ValueError):
        raise VaultError("إعدادات الاشتقاق في الملف مش صالحة")
    if n < KDF_MIN_N or n > 2 ** 20 or (n & (n - 1)):
        raise VaultError("إعدادات الاشتقاق في الملف أضعف من المسموح")
    return n


def derive_key(passphrase: str, salt: bytes, *, n: int = KDF_N) -> bytes:
    if not (passphrase or "").strip():
        raise VaultError("عبارة الاسترداد مطلوبة")
    if len(passphrase.strip()) < MIN_PASSPHRASE:
        raise VaultError(f"عبارة الاسترداد لازم {MIN_PASSPHRASE} حرف على الأقل")
    return __import__("hashlib").scrypt(passphrase.encode("utf-8"), salt=salt,
                                        n=int(n), r=8, p=1, dklen=32,
                                        maxmem=KDF_MAXMEM)


@dataclass
class Vault:
    path: str
    salt: bytes
    key: bytes = field(repr=False)      # المفتاح عمره ما يظهر في repr
    records: dict[str, dict] = field(default_factory=dict)
    version: int = VAULT_VERSION
    generation: int = 0          # كل حفظ بيزوّدها: نسخة قديمة مابتتقبلش
    recovered_from_backup: bool = False
    _lock: object = field(default_factory=threading.Lock, repr=False, compare=False)

    # ---------------------------------------------------------------- إنشاء
    @classmethod
    def create(cls, path: str, passphrase: str) -> "Vault":
        salt = os.urandom(16)
        vault = cls(path=path, salt=salt, key=derive_key(passphrase, salt))
        vault.save()
        return vault

    @classmethod
    def open(cls, path: str, passphrase: str) -> "Vault":
        # الأصل، وبعده النسخ الاحتياطية من الأحدث للأقدم — بس لو الأصل مش موجود.
        candidates = [path]
        if not os.path.exists(path):
            candidates = [p for p in (path + ".bak", path + ".bak.1") if os.path.exists(p)]
            if not candidates:
                raise VaultError("مفيش خزنة على المسار ده")
        problem: Exception | None = None
        for candidate in candidates:
            try:
                return cls._open_one(candidate, passphrase, original=path)
            except VaultError as exc:
                problem = exc
        raise problem or VaultError("الخزنة مش مفتوحة")

    @classmethod
    def _open_one(cls, path: str, passphrase: str, *, original: str) -> "Vault":
        recovered = path != original
        if os.path.getsize(path) > MAX_VAULT_BYTES:
            raise VaultError(f"الخزنة أكبر من {MAX_VAULT_BYTES} بايت — مش هفتحها")
        with open(path, "rb") as fh:
            raw = fh.read(MAX_VAULT_BYTES + 1)
        try:
            header, payload = raw.split(b"\n", 1)
            meta = json.loads(header.decode("utf-8"))
            salt = base64.b64decode(meta["salt"])
        except Exception as exc:  # ملف مش من عندنا، أو اتقصّ
            raise VaultError("الملف مش صالح — اتغيّر أو مش خزنة كيميت") from exc
        key = derive_key(passphrase, salt, n=_kdf_n_from(meta))
        try:
            sealed = base64.b64decode(payload, validate=True)
            generation = int(meta.get("gen", 0))
            # مرشّح واحد بس: رقم الهيدر. مفيش رجوع لصفر (كان بيسمح بتبديل الصفوف).
            plain = privacy.open_sealed(
                key, sealed, aad=b"kemet-vault:" + str(generation).encode("ascii"))
            data = json.loads(plain.decode("utf-8"))
            if int(data.get("generation", -1)) != generation:
                raise VaultError("رقم النسخة جوه الملف مش مطابق للهيدر — مش هفتحها")
        except VaultError:
            raise
        except Exception as exc:  # تلاعب، عبارة غلط، أو محتوى مش JSON
            raise VaultError("عبارة الاسترداد غلط أو الملف اتغيّر") from exc
        last_seen = _last_generation(original)
        if not recovered and generation < last_seen:
            raise VaultError("دي نسخة قديمة من الخزنة (rollback) — مش هفتحها")
        _remember_generation(original, generation)
        vault = cls(path=original, salt=salt, key=key,
                    records=data.get("records", {}), version=data.get("version", 1),
                    generation=generation)
        vault.recovered_from_backup = recovered
        return vault

    # ---------------------------------------------------------------- بيانات
    def put(self, name: str, value: str, *, save: bool = True) -> None:
        if not (name or "").strip():
            raise VaultError("اسم الحقل مطلوب")
        self.records[name] = {"v": value, "at": _now()}
        if save:
            self.save()

    def get(self, name: str) -> str | None:
        item = self.records.get(name)
        if not item or item.get("deleted"):
            return None
        return item["v"]

    def delete(self, name: str, *, save: bool = True) -> bool:
        """الحذف بيحط شاهد (tombstone) بدل ما يمسح، عشان مايرجعش من جهاز تاني."""
        if name not in self.records:
            return False
        self.records[name] = {"v": "", "at": _now(), "deleted": True}
        if save:
            self.save()
        return True

    def names(self) -> list[str]:
        return sorted(self.records)

    # ---------------------------------------------------------------- حفظ
    def payload(self, generation: int | None = None) -> bytes:
        gen = self.generation if generation is None else int(generation)
        body = json.dumps({"version": self.version, "generation": gen,
                           "records": self.records},
                          ensure_ascii=False, sort_keys=True).encode("utf-8")
        sealed = privacy.seal(self.key, body,
                              aad=b"kemet-vault:" + str(gen).encode("ascii"))
        header = json.dumps({"v": self.version, "gen": gen,
                             "salt": base64.b64encode(self.salt).decode("ascii"),
                             "kdf": {"name": "scrypt", "n": KDF_N, "r": 8, "p": 1},
                             "created": _now()}, sort_keys=True).encode("utf-8")
        return header + b"\n" + base64.b64encode(sealed)

    def save(self) -> str:
        # الرقم الجديد بيتحسب محليًا، ومبيبقاش هو رقم الخزنة غير بعد نجاح الاستبدال.
        new_gen = self.generation + 1
        data = self.payload(new_gen)
        if len(data) > MAX_VAULT_BYTES:
            raise VaultError(f"الخزنة أكبر من {MAX_VAULT_BYTES} بايت — مش هحفظ")
        directory = os.path.dirname(self.path) or "."
        with self._lock, _file_lock(self.path + ".lock"):
            fd, tmp = tempfile.mkstemp(dir=directory, prefix=".kemet-vault-", suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.chmod(tmp, 0o600)
                self._rotate_backup()
                os.replace(tmp, self.path)
            except BaseException:
                with contextlib.suppress(OSError):
                    os.unlink(tmp)
                raise
        self.generation = new_gen
        _remember_generation(self.path, new_gen)
        try:
            dir_fd = os.open(os.path.dirname(self.path) or ".", os.O_DIRECTORY)
        except OSError:
            dir_fd = None
        if dir_fd is not None:
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        return self.path

    def _rotate_backup(self) -> None:
        """نسخة احتياطية بالتدوير: بننسخ الأصل (مش بننقله) فمفيش لحظة يختفي فيها."""
        if not os.path.exists(self.path):
            return
        with contextlib.suppress(OSError):
            os.replace(self.path + ".bak.1", self.path + ".bak.2")
        with contextlib.suppress(OSError):
            os.replace(self.path + ".bak", self.path + ".bak.1")
        with contextlib.suppress(OSError):
            shutil.copyfile(self.path, self.path + ".bak")

    # ---------------------------------------------------------------- نقل
    def blob_for_server(self) -> str:
        """الصندوق اللي السيرفر بيخزنه: مشفّر، ومفيش فيه نص مقروء."""
        return base64.b64encode(self.payload()).decode("ascii")

    @classmethod
    def open_bytes(cls, raw: bytes, passphrase: str, path: str) -> "Vault":
        """فتح من الذاكرة: مفيش ملف مؤقت، وتتبّع الجيل على المسار النهائي."""
        try:
            header, payload = raw.split(b"\n", 1)
            meta = json.loads(header.decode("utf-8"))
            salt = base64.b64decode(meta["salt"])
        except Exception as exc:  # noqa: BLE001
            raise VaultError("الصندوق مش صالح") from exc
        key = derive_key(passphrase, salt, n=_kdf_n_from(meta))
        try:
            sealed = base64.b64decode(payload, validate=True)
            generation = int(meta.get("gen", 0))
            plain = privacy.open_sealed(
                key, sealed, aad=b"kemet-vault:" + str(generation).encode("ascii"))
            data = json.loads(plain.decode("utf-8"))
            if int(data.get("generation", -1)) != generation:
                raise VaultError("رقم النسخة جوه الصندوق مش مطابق للهيدر — مش هفتحه")
        except VaultError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VaultError("عبارة الاسترداد غلط أو الصندوق اتغيّر") from exc
        if generation < _last_generation(path):
            raise VaultError("دي نسخة قديمة من الخزنة (rollback) — مش هفتحها")
        _remember_generation(path, generation)
        return cls(path=path, salt=salt, key=key, records=data.get("records", {}),
                   version=data.get("version", 1), generation=generation)

    @classmethod
    def from_blob(cls, blob: str, passphrase: str, path: str) -> "Vault":
        text = (blob or "").strip()
        # الفحص قبل الفك: صندوق ضخم من السيرفر ماياكلش الذاكرة.
        if (len(text) // 4) * 3 > MAX_VAULT_BYTES + 16:
            raise VaultError(f"الصندوق أكبر من {MAX_VAULT_BYTES} بايت — مش هفتحه")
        return cls.open_bytes(base64.b64decode(text.encode("ascii")), passphrase, path)

    def merge(self, other: "Vault", *, save: bool = True) -> int:
        """دمج جهازين: الأحدث وقتًا بيكسب، والحقل المحذوف مايرجعش."""
        added = 0
        for name, item in other.records.items():
            current = self.records.get(name)
            if current is None:
                self.records[name] = item
                added += 1
                continue
            if _at_epoch(item) <= _at_epoch(current):
                continue
            if current.get("deleted") and not item.get("deleted"):
                continue          # حذفه هنا بعد وقت أحدث: مايرجعش
            self.records[name] = item
            added += 1
        if save and added:
            self.save()
        return added


@dataclass
class MigrationPlan:
    move: list[str]
    requires_approval: bool = True
    approved: bool = False

    def summary(self) -> str:
        return (f"{len(self.move)} حقل هيتنقل للجهاز ويتمسح من السيرفر. "
                f"محتاج موافقة صريحة قبل الحذف.")


def plan_migration(server_records: dict[str, str]) -> MigrationPlan:
    return MigrationPlan(move=sorted(server_records))


def migrate(plan: MigrationPlan, vault: Vault, server_records: dict[str, str],
            *, approved: bool) -> dict:
    """النقل بيحصل دايمًا؛ الحذف من السيرفر محتاج موافقة منفصلة."""
    plan.approved = bool(approved)     # معنى واحد للموافقة: المعامل ده
    moved, skipped = [], []
    for name in plan.move:
        if name not in server_records:
            continue
        current = vault.records.get(name)
        record = server_records[name]
        # صيغة سجل السيرفر: {"v": ..., "at": ...} — بناخد القيمة بس للخزنة.
        value = record.get("v") if isinstance(record, dict) else record
        server_at = _at_epoch(record if isinstance(record, dict) else {})
        if current is not None and _at_epoch(current) > server_at:
            skipped.append(name)          # المحلي أحدث: مش بنكتب فوقه
            continue
        vault.put(name, "" if value is None else str(value), save=False)
        moved.append(name)
    vault.save()
    if not approved:
        return {"moved": moved, "skipped_newer_local": skipped, "deleted_on_server": [],
                "note": "اتنقلت للجهاز. الحذف من السيرفر مستني موافقتك."}
    # الحذف الفعلي مش اتعمل في النداء ده، فمش بنقول إنه اتعمل.
    return {"moved": moved, "skipped_newer_local": skipped, "deleted_on_server": [],
            "pending_server_delete": list(moved),
            "note": "اتنقلت للجهاز. الحذف من السيرفر لسه محتاج نداء حذف فعلي."}


def limits() -> dict[str, str]:
    return {
        "local": "البيانات مشفّرة على جهازك، والمفتاح من عبارة استرداد بيعرفها هو بس.",
        "server": "السيرفر بيخزّن صندوق مشفّر ومش قادر يفكه.",
        "provider": "اللي بيتبعت لمزوّد الموديل وقت الرد بس — مش الخزنة كلها.",
        "lost_passphrase": "لو ضاعت عبارة الاسترداد، البيانات مفيش طريقة ترجع — "
                           "ده ثمن إن السيرفر مش قادر يقراها.",
    }
