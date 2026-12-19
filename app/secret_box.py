"""Encrypt a small secret before it goes into the database.

Standard library only (the tree has no crypto dependency): a keystream
from HMAC-SHA256 in counter mode, XORed with the plaintext, then an
HMAC-SHA256 tag over nonce and ciphertext (encrypt-then-MAC). Keys are
derived from a master secret with HMAC, one for encryption and one for the
tag.

The master secret is KEMET_SETTINGS_SECRET when set. Otherwise a random
key is generated once and kept in KEMET_DATA_DIR/settings.key (mode 0600),
never in the database. So a database dump or backup alone does not reveal
the stored API key. It does NOT protect against someone who can read both
the database and the server's data directory, or who can run code inside
the app. Losing the key file makes the stored key unreadable: the app then
treats it as "not set" and the key has to be entered again.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
from pathlib import Path

VERSION = "v1"
NONCE_BYTES = 16
TAG_BYTES = 32


class SecretBoxError(Exception):
    """The value could not be decrypted (wrong key, damaged, or tampered)."""


def _master(data_dir: str, configured: str) -> bytes:
    if configured and configured.strip():
        return configured.strip().encode("utf-8")

    directory = Path(data_dir or "./data")
    directory.mkdir(parents=True, exist_ok=True)
    key_path = directory / "settings.key"

    if key_path.exists():
        return key_path.read_bytes().strip()

    key = secrets.token_hex(32).encode("ascii")
    # O_EXCL so two processes starting together cannot overwrite each other.
    try:
        fd = os.open(str(key_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return key_path.read_bytes().strip()
    with os.fdopen(fd, "wb") as handle:
        handle.write(key)
    return key


def _derive(master: bytes, label: bytes) -> bytes:
    return hmac.new(master, b"kemet-secret-box:" + label, hashlib.sha256).digest()


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks = []
    counter = 0
    while sum(len(b) for b in blocks) < length:
        blocks.append(
            hmac.new(
                key, nonce + counter.to_bytes(8, "big"), hashlib.sha256
            ).digest()
        )
        counter += 1
    return b"".join(blocks)[:length]


def encrypt(plaintext: str, *, data_dir: str = "./data", secret: str = "") -> str:
    master = _master(data_dir, secret)
    nonce = secrets.token_bytes(NONCE_BYTES)
    raw = plaintext.encode("utf-8")
    stream = _keystream(_derive(master, b"enc"), nonce, len(raw))
    cipher = bytes(a ^ b for a, b in zip(raw, stream))
    tag = hmac.new(_derive(master, b"mac"), nonce + cipher, hashlib.sha256).digest()
    blob = base64.urlsafe_b64encode(nonce + cipher + tag).decode("ascii")
    return f"{VERSION}.{blob}"


def decrypt(token: str, *, data_dir: str = "./data", secret: str = "") -> str:
    try:
        version, blob = token.split(".", 1)
        if version != VERSION:
            raise ValueError("version")
        data = base64.urlsafe_b64decode(blob.encode("ascii"))
        if len(data) < NONCE_BYTES + TAG_BYTES:
            raise ValueError("short")
        nonce = data[:NONCE_BYTES]
        cipher = data[NONCE_BYTES:-TAG_BYTES]
        tag = data[-TAG_BYTES:]
        master = _master(data_dir, secret)
        expected = hmac.new(
            _derive(master, b"mac"), nonce + cipher, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(tag, expected):
            raise ValueError("tag")
        stream = _keystream(_derive(master, b"enc"), nonce, len(cipher))
        return bytes(a ^ b for a, b in zip(cipher, stream)).decode("utf-8")
    except Exception as exc:
        # Never include the token or any part of the plaintext in the error.
        raise SecretBoxError("Stored secret could not be decrypted.") from exc
