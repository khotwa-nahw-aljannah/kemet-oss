"""خصوصية البيانات: تشفير على السيرفر، تقليل اللي بيطلع للمزوّد، ومنع التتبع.

ثلاث حاجات بس، وكل واحدة ليها اختبار:
١. تشفير الحقول الحسّاسة على السيرفر بمفتاح من متغيرات البيئة (مش في الكود).
٢. تقليل سياق المزوّد: يتبعت اللي الرد محتاجه بس.
٣. حارس ضد أي تتبع: لو فيه إعداد تحليلات مفعّل، بيرفض ويقول.

التشفير هنا ChaCha20-Poly1305 مكتوب من المواصفة (RFC 8439) بالمكتبة القياسية،
عشان المشروع يفضل من غير تبعيات. ده AEAD: أي تغيير في النص المشفّر بيترفض.
الحد اللي لازم يتقال بصراحة: السيرفر نفسه شايف البيانات وقت فك التشفير،
ومزوّد الموديل شايف اللي بنبعته له وقت الطلب — التشفير بيحمي التخزين، مش اللحظة.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
from functools import lru_cache
import secrets
import struct

KEY_ENV = "KEMET_DATA_KEY"
OLD_KEY_ENV = "KEMET_DATA_KEY_OLD"        # للقراءة بس وقت الrotation
SALT_ENV = "KEMET_SALT_FILE"
ENVELOPE_PREFIX = "v1:"      # الصيغة القديمة: مفتاح واحد، بتتقري لحد اليوم
ENVELOPE_V2 = "v2:"          # الصيغة الحالية: معاها معرّف المفتاح (kid)
ENVELOPE_CURRENT = ENVELOPE_V2   # اللي بيتكتب دلوقتي
NONCE_BYTES = 12
TAG_BYTES = 16

# أسماء إعدادات معروفة للتحليلات/التتبع. وجودها مفعّل = رفض.
TRACKING_ENV = (
    "SENTRY_DSN", "POSTHOG_API_KEY", "MIXPANEL_TOKEN", "AMPLITUDE_API_KEY",
    "SEGMENT_WRITE_KEY", "GOOGLE_ANALYTICS_ID", "GA_MEASUREMENT_ID",
    "HOTJAR_ID", "FULLSTORY_ORG", "DATADOG_API_KEY", "NEW_RELIC_LICENSE_KEY",
    "LOGTAIL_SOURCE_TOKEN", "PAPERTRAIL_URL",
)


class PrivacyError(RuntimeError):
    """رفض مقصود: مفتاح ناقص، نص متلاعب فيه، أو تتبع مفعّل."""


# --------------------------------------------------------------- ChaCha20
def _rotl(value: int, bits: int) -> int:
    return ((value << bits) & 0xFFFFFFFF) | (value >> (32 - bits))


def _quarter_round(state: list[int], a: int, b: int, c: int, d: int) -> None:
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] = _rotl(state[d] ^ state[a], 16)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] = _rotl(state[b] ^ state[c], 12)
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] = _rotl(state[d] ^ state[a], 8)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] = _rotl(state[b] ^ state[c], 7)


def _block(key: bytes, counter: int, nonce: bytes) -> bytes:
    constants = b"expand 32-byte k"
    state = list(struct.unpack("<4I", constants))
    state += list(struct.unpack("<8I", key))
    state.append(counter & 0xFFFFFFFF)
    state += list(struct.unpack("<3I", nonce))
    working = list(state)
    for _ in range(10):
        _quarter_round(working, 0, 4, 8, 12)
        _quarter_round(working, 1, 5, 9, 13)
        _quarter_round(working, 2, 6, 10, 14)
        _quarter_round(working, 3, 7, 11, 15)
        _quarter_round(working, 0, 5, 10, 15)
        _quarter_round(working, 1, 6, 11, 12)
        _quarter_round(working, 2, 7, 8, 13)
        _quarter_round(working, 3, 4, 9, 14)
    out = [(working[i] + state[i]) & 0xFFFFFFFF for i in range(16)]
    return struct.pack("<16I", *out)


def _chacha20(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    out = bytearray()
    for index in range(0, len(data), 64):
        chunk = data[index:index + 64]
        stream = _block(key, counter + index // 64, nonce)
        out += bytes(a ^ b for a, b in zip(chunk, stream))
    return bytes(out)


# --------------------------------------------------------------- Poly1305
def _poly1305(key: bytes, message: bytes) -> bytes:
    r = int.from_bytes(key[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    s = int.from_bytes(key[16:], "little")
    p = (1 << 130) - 5
    acc = 0
    for index in range(0, len(message), 16):
        chunk = message[index:index + 16]
        n = int.from_bytes(chunk + b"\x01", "little")
        acc = ((acc + n) * r) % p
    return ((acc + s) & ((1 << 128) - 1)).to_bytes(16, "little")


def _pad16(data: bytes) -> bytes:
    return b"" if len(data) % 16 == 0 else b"\x00" * (16 - len(data) % 16)


def seal(key: bytes, plaintext: bytes, *, aad: bytes = b"",
         nonce: bytes | None = None) -> bytes:
    """تشفير + بصمة في خطوة واحدة: nonce || ciphertext || tag."""
    if len(key) != 32:
        raise PrivacyError("المفتاح لازم 32 بايت")
    nonce = nonce or secrets.token_bytes(NONCE_BYTES)
    if len(nonce) != NONCE_BYTES:
        raise PrivacyError("الnonce لازم 12 بايت")
    otk = _block(key, 0, nonce)[:32]
    ciphertext = _chacha20(key, 1, nonce, plaintext)
    mac_input = (aad + _pad16(aad) + ciphertext + _pad16(ciphertext)
                 + struct.pack("<Q", len(aad)) + struct.pack("<Q", len(ciphertext)))
    tag = _poly1305(otk, mac_input)
    return nonce + ciphertext + tag


def open_sealed(key: bytes, sealed: bytes, *, aad: bytes = b"") -> bytes:
    """فك التشفير، ويرفض أي نص اتغيّر أو مفتاح غلط."""
    if len(key) != 32:
        raise PrivacyError("المفتاح لازم 32 بايت")
    if len(sealed) < NONCE_BYTES + TAG_BYTES:
        raise PrivacyError("النص المشفّر أقصر من اللازم")
    nonce = sealed[:NONCE_BYTES]
    tag = sealed[-TAG_BYTES:]
    ciphertext = sealed[NONCE_BYTES:-TAG_BYTES]
    otk = _block(key, 0, nonce)[:32]
    mac_input = (aad + _pad16(aad) + ciphertext + _pad16(ciphertext)
                 + struct.pack("<Q", len(aad)) + struct.pack("<Q", len(ciphertext)))
    if not hmac.compare_digest(_poly1305(otk, mac_input), tag):
        raise PrivacyError("النص المشفّر اتغيّر أو المفتاح غلط")
    return _chacha20(key, 1, nonce, ciphertext)


# --------------------------------------------------------------- المفتاح
_HEX_RE = __import__("re").compile(r"^[0-9a-fA-F]+$")
KDF_N = 2 ** 15
KDF_MAXMEM = 128 * 1024 * 1024


class KeyRing:
    """المفاتيح بتتحمّل مرة واحدة عند الإقلاع، والملف بيتقرا من مكانه.

    كل مفتاح ليه معرّف (kid) مشتق منه، فتقدر تغيّر المفتاح وتقرا القديم
    في نفس الوقت — من غير ما تفك وتعيد تشفير كل حاجة في لحظة.
    """

    def __init__(self, keys: dict[str, bytes], current: str) -> None:
        if not keys or current not in keys:
            raise PrivacyError("حلقة المفاتيح فاضية أو مفتاحها الحالي مش موجود")
        self._keys = dict(keys)
        self.current = current

    @staticmethod
    def kid_for(key: bytes) -> str:
        return hashlib.sha256(key).hexdigest()[:8]

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, *,
                 salt_path: str | None = None) -> "KeyRing":
        env = dict(os.environ if env is None else env)
        keys: dict[str, bytes] = {}
        current = ""
        for name, is_current in ((KEY_ENV, True), (OLD_KEY_ENV, False)):
            raw = (env.get(name) or "").strip()
            if not raw:
                continue
            key = _key_from_raw(raw, env, salt_path)
            kid = cls.kid_for(key)
            keys[kid] = key
            if is_current:
                current = kid
        if not current:
            raise PrivacyError(f"مفتاح التشفير مش مضبوط ({KEY_ENV})")
        return cls(keys, current)

    def key(self, kid: str) -> bytes:
        try:
            return self._keys[kid]
        except KeyError as exc:
            raise PrivacyError(f"مفتاح مش معروف: {kid}") from exc

    def field_key(self, kid: str, field: str) -> bytes:
        return hmac.new(self.key(kid), f"field:{field}".encode("utf-8"),
                        hashlib.sha256).digest()


def scrub_env() -> list[str]:
    """المفتاح مايفضلش في البيئة بعد الإقلاع: العمليات الابنة مش هتشوفه."""
    removed = []
    for name in (KEY_ENV, OLD_KEY_ENV):
        if name in os.environ:
            del os.environ[name]
            removed.append(name)
    return removed


def _salt_bytes(env: dict[str, str], salt_path: str | None) -> bytes:
    """الملح عشوائي لكل تثبيت، ومحفوظ في ملف — مش ثابت في الكود."""
    path = salt_path or (env.get(SALT_ENV) or "").strip()
    if not path:
        raise PrivacyError(f"ملف الملح مطلوب ({SALT_ENV}) — مفيش ملح ثابت في الكود")
    try:
        with open(path, "rb") as fh:
            salt = fh.read()
    except FileNotFoundError:
        salt = os.urandom(16)
        with open(path, "wb") as fh:
            fh.write(salt)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(path, 0o600)
    if len(salt) < 16:
        raise PrivacyError("ملف الملح تالف")
    return salt[:16]


@lru_cache(maxsize=8)
def _derived_key(digest: str, salt: bytes) -> bytes:
    """الاشتقاق بيتحسب مرة لكل (بصمة عبارة، ملح) — والعبارة نفسها مش بتتخزّن."""
    return hashlib.scrypt(digest.encode("ascii"), salt=salt, n=KDF_N, r=8, p=1,
                          dklen=32, maxmem=KDF_MAXMEM)


def _key_from_raw(raw: str, env: dict[str, str], salt_path: str | None) -> bytes:
    if _HEX_RE.match(raw):
        key = bytes.fromhex(raw)
        if len(key) != 32:
            raise PrivacyError(f"المفتاح لازم 64 خانة سِتّ عشرية (32 بايت) — الطول الحالي {len(key)}")
        return key
    salt = _salt_bytes(env, salt_path)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()   # العبارة نفسها مش بتتحفظ
    return _derived_key(digest, salt)


def master_key(env: dict[str, str] | None = None, *,
               salt_path: str | None = None) -> bytes:
    """المفتاح من البيئة بس. مفيش مفتاح مكتوب في الكود.

    قيمة سِتّ عشرية بطول غلط بترفض صراحةً — مش بتتحوّل لمفتاح تاني بصمت.
    """
    env = dict(os.environ if env is None else env)
    raw = (env.get(KEY_ENV) or "").strip()
    if not raw:
        raise PrivacyError(f"مفتاح التشفير مش مضبوط ({KEY_ENV})")
    return _key_from_raw(raw, env, salt_path)


def field_key(master: bytes, field: str) -> bytes:
    """مفتاح لكل حقل: تسريب حقل واحد مبيفتحش الباقي."""
    return hmac.new(master, f"field:{field}".encode("utf-8"), hashlib.sha256).digest()


def _aad(field: str, record_id: str = "", kid: str = "") -> bytes:
    return f"{kid}|{field}|{record_id}".encode("utf-8")


def encrypt_field(value: str, field: str, env: dict[str, str] | None = None,
                  *, record_id: str = "", ring: "KeyRing | None" = None,
                  salt_path: str | None = None) -> str:
    ring = ring or KeyRing.from_env(env, salt_path=salt_path)
    kid = ring.current
    sealed = seal(ring.field_key(kid, field), (value or "").encode("utf-8"),
                  aad=_aad(field, record_id, kid))
    return ENVELOPE_V2 + kid + ":" + base64.urlsafe_b64encode(sealed).decode("ascii")


def decrypt_field(token: str, field: str, env: dict[str, str] | None = None,
                  *, record_id: str = "", ring: "KeyRing | None" = None,
                  salt_path: str | None = None) -> str:
    body = token or ""
    ring = ring or KeyRing.from_env(env, salt_path=salt_path)
    if body.startswith(ENVELOPE_V2):
        try:
            kid, payload = body[len(ENVELOPE_V2):].split(":", 1)
        except ValueError as exc:
            raise PrivacyError("الغلاف مش صالح") from exc
        try:
            raw = base64.urlsafe_b64decode(payload.encode("ascii"))
        except Exception as exc:  # noqa: BLE001
            raise PrivacyError("النص المشفّر مش صالح") from exc
        plain = open_sealed(ring.field_key(kid, field), raw,
                            aad=_aad(field, record_id, kid))
    elif body.startswith(ENVELOPE_PREFIX):
        # صيغة قديمة: kid ثابت "v1" والـAAD من غير رقم المفتاح.
        try:
            raw = base64.urlsafe_b64decode(body[len(ENVELOPE_PREFIX):].encode("ascii"))
        except Exception as exc:  # noqa: BLE001
            raise PrivacyError("النص المشفّر مش صالح") from exc
        key = ring.field_key(ring.current, field)
        try:
            plain = open_sealed(key, raw, aad=f"{field}|{record_id}".encode("utf-8"))
        except PrivacyError:
            if not record_id:
                raise
            plain = open_sealed(key, raw, aad=f"{field}|".encode("utf-8"))
    else:
        raise PrivacyError("النص مش مشفّر بالشكل المعروف")
    try:
        return plain.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PrivacyError("النص المشفّر مش نص صالح") from exc


def is_encrypted(value: str) -> bool:
    return isinstance(value, str) and (value.startswith(ENVELOPE_V2)
                                      or value.startswith(ENVELOPE_PREFIX))


SENSITIVE_FIELDS = ("phone", "email", "message_body", "memory_note", "file_text")


# --------------------------------------------------------------- التقليل
def minimize_context(*, user_message: str, retrieved=(), instructions: str = "",
                     profile_fields=(), max_chars: int = 2000) -> dict:
    """اللي بيتبعت للمزوّد: السؤال + اللي اتجاب من المصادر + التعليمات.

    تاريخ المحادثة كامل، ومعرّفات الحساب، وأي بيانات مش محتاجة للرد: مبيتبعتش.
    """
    pieces: list[str] = []
    if instructions:
        pieces.append(instructions.strip())
    if user_message:
        pieces.append(user_message.strip())
    for item in retrieved:
        text = str(item).strip()
        if text:
            pieces.append(text)
    body = "\n".join(pieces)[:max_chars]
    return {
        "text": body,
        "chars": len(body),
        "sent_profile_fields": [],
        "dropped": [f for f in profile_fields if f not in ()],
        "note": "مفيش تاريخ محادثة ولا معرّفات حساب في الطلب",
    }


def tracking_guard(env: dict[str, str] | None = None) -> list[str]:
    """بيرجّع أسماء أدوات التتبع المفعّلة. قايمة فاضية = نظيف."""
    env = dict(os.environ if env is None else env)
    return [name for name in TRACKING_ENV if (env.get(name) or "").strip()]


def assert_no_tracking(env: dict[str, str] | None = None) -> None:
    found = tracking_guard(env)
    if found:
        raise PrivacyError("فيه تتبع مفعّل: " + ", ".join(found))


def limits() -> dict[str, str]:
    """حدود اللي التشفير مش بيغطيه — بتتقال للمستخدم مش بتتخفي."""
    return {
        "at_rest": "البيانات المشفّرة محمية على القرص والنسخ الاحتياطي.",
        "server": "السيرفر بيفك التشفير وقت المعالجة، فالسيرفر نفسه شايف البيانات لحظتها.",
        "provider": "مزوّد الموديل شايف اللي بنبعته وقت الطلب بس — مش تاريخ المحادثة ولا بيانات الحساب.",
        "keys": "المفتاح في متغيرات البيئة عند الاستضافة، مش في الكود ولا في المستودع.",
    }
