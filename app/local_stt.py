"""تحويل الصوت محليًا بـwhisper.cpp: مفيش صوت بيطلع لبرّه.

المحرك مجاني ومفتوح المصدر (MIT). فيه وضعين:

1. **سيرفر مقيم** (`KEMET_LOCAL_STT_SERVER`) — عملية whisper-server شغالة
   على localhost، والتحويل بيتبعت لها HTTP. ده الوضع المفضّل: تحميل الموديل
   بيحصل مرة واحدة، مش ١٢-١٣ ثانية ضايعة مع كل فويس نوت.
2. **تنفيذي لكل طلب** (`KEMET_LOCAL_STT_BIN` + `KEMET_LOCAL_STT_MODEL`) —
   احتياطي بسيط لو السيرفر مش شغال.

مفيش تنزيل ولا تثبيت تلقائي: لو مفيش سيرفر ولا تنفيذي، `available()` بترجّع
False، والمسار اللي فوق بيرفض الصوت برسالة واضحة بدل ما يبعته للسحابة.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

MAX_SECONDS = 120.0          # سقف زمن التحويل المحلي، مش سقف طول الصوت
SERVER_START_TIMEOUT = 30.0  # أقصى انتظار لسيرفر بيبدأ


def _bin_path() -> str:
    return (os.environ.get("KEMET_LOCAL_STT_BIN") or "").strip()


def _model_path() -> str:
    return (os.environ.get("KEMET_LOCAL_STT_MODEL") or "").strip()


def server_url() -> str:
    """عنوان السيرفر المقيم، أو نص فاضي لو مش معدّ."""
    value = (os.environ.get("KEMET_LOCAL_STT_SERVER") or "").strip().rstrip("/")
    try:
        url = urlsplit(value)
        if (url.scheme in ("http", "https") and url.hostname in ("127.0.0.1", "::1")
                and not url.username and not url.password and not url.path and not url.query and not url.fragment):
            return value
    except ValueError:
        pass
    return ""


def _server_bin() -> str:
    """تنفيذي whisper-server: بيئة، أو جنب التنفيذي العادي، أو في PATH."""
    explicit = (os.environ.get("KEMET_LOCAL_STT_SERVER_BIN") or "").strip()
    if explicit:
        return explicit
    binary = _bin_path()
    if binary:
        candidate = os.path.join(os.path.dirname(binary), "whisper-server")
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return shutil.which("whisper-server") or ""


def _cli_ready() -> bool:
    binary = _bin_path()
    model = _model_path()
    if not binary or not model:
        return False
    if not (os.path.isfile(binary) and os.access(binary, os.X_OK)):
        return False
    return os.path.isfile(model) and os.path.getsize(model) > 0


def available() -> bool:
    """محرك محلي جاهز: سيرفر مقيم معدّ، أو تنفيذي وموديل موجودين."""
    return bool(server_url()) or _cli_ready()


def ready() -> bool:
    """A working loopback server or configured local executable is required."""
    return _cli_ready() or healthy()


def _ffmpeg() -> str:
    for candidate in ("ffmpeg", "/opt/instinct/media/bin/ffmpeg"):
        found = shutil.which(candidate) if "/" not in candidate else candidate
        if found and os.path.isfile(found):
            return found
    return ""


def to_wav16k(source: str, target: str) -> bool:
    """تحويل لأي صيغة لـWAV 16kHz أحادي، وهي اللي whisper.cpp بيقراها."""
    ffmpeg = _ffmpeg()
    if not ffmpeg:
        return False
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", source,
         "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", target],
        capture_output=True, text=True, timeout=MAX_SECONDS, check=False,
    )
    return result.returncode == 0 and os.path.isfile(target)


def healthy(url: str | None = None, timeout: float = 1.5) -> bool:
    """السيرفر بيرد؟ (GET / بيرجّع 200 لما يكون جاهز)."""
    target = (url or server_url()).rstrip("/")
    if not target:
        return False
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        with opener.open(target + "/", timeout=timeout) as response:
            return 200 <= getattr(response, "status", 200) < 300
    except Exception:
        return False


def _multipart(path: str, language: str) -> tuple[bytes, str]:
    boundary = "----kemet-local-stt"
    with open(path, "rb") as handle:
        audio = handle.read()
    parts = bytearray()
    for name, value in (
        ("response_format", "json"),
        ("language", language),
        ("temperature", "0.0"),
    ):
        parts += (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n"
            f"\r\n{value}\r\n"
        ).encode()
    parts += (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
        f"filename=\"{os.path.basename(path)}\"\r\n"
        f"Content-Type: audio/wav\r\n\r\n"
    ).encode()
    parts += audio + b"\r\n" + f"--{boundary}--\r\n".encode()
    return bytes(parts), f"multipart/form-data; boundary={boundary}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _post_audio(path: str, url: str, language: str) -> str:
    """طلب واحد للسيرفر المقيم. بيرمي استثناء لو السيرفر مش راضي."""
    body, content_type = _multipart(path, language)
    request = urllib.request.Request(
        url.rstrip("/") + "/inference", data=body,
        headers={"Content-Type": content_type}, method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    with opener.open(request, timeout=MAX_SECONDS) as response:
        payload = json.loads((response.read() or b"{}").decode("utf-8", "replace"))
    text = payload.get("text") if isinstance(payload, dict) else ""
    return " ".join(str(text or "").split())


def _run_cli(path: str, language: str) -> str:
    if not _cli_ready():
        return ""
    result = subprocess.run(
        [_bin_path(), "-m", _model_path(), "-f", path, "-l", language, "-nt"],
        capture_output=True, text=True, timeout=MAX_SECONDS, check=False,
    )
    if result.returncode != 0:
        return ""
    lines = [line.strip() for line in (result.stdout or "").splitlines()]
    text = " ".join(line for line in lines if line and not line.startswith("whisper_"))
    return " ".join(text.split())


def transcribe_file(path: str, *, language: str = "ar") -> str:
    """نص الملف من المحرك المحلي، أو نص فاضي لو فشل.

    السيرفر المقيم الأول (مفيش تحميل موديل مع كل طلب)، والتنفيذي احتياطي.
    """
    url = server_url()
    if url:
        try:
            text = _post_audio(path, url, language)
            if text:
                return text
            logger.info("local server returned no text")
        except Exception as exc:  # noqa: BLE001 - أي فشل بيرجع للاحتياطي
            logger.warning("local server transcription failed: %s", type(exc).__name__)
    return _run_cli(path, language)


def transcribe_bytes(data: bytes, *, suffix: str = ".ogg", language: str = "ar") -> str:
    """من بايتات الرسالة لنص، والملفات المؤقتة بتتمسح في كل الحالات."""
    if not available() or not data:
        return ""
    workdir = tempfile.mkdtemp(prefix="kemet-stt-")
    source = os.path.join(workdir, "in" + suffix)
    target = os.path.join(workdir, "in.wav")
    try:
        with open(source, "wb") as handle:
            handle.write(data)
        if not to_wav16k(source, target):
            return ""
        return transcribe_file(target, language=language)
    except Exception:
        return ""
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def server_command(*, language: str = "ar", host: str = "127.0.0.1", port: int = 8081) -> list[str]:
    """أمر تشغيل السيرفر المقيم (whisper-server) على الموديل المحلي."""
    binary = _server_bin()
    model = _model_path()
    if not binary or not model:
        return []
    threads = str(int(os.environ.get("KEMET_LOCAL_STT_THREADS") or "1"))
    return [binary, "-m", model, "-l", language, "--host", host,
            "--port", str(port), "-t", threads]


def ensure_server(*, language: str = "ar") -> bool:
    """السيرفر شغال؟ ولو لأ ومسموح بالتشغيل التلقائي، بيبدأ وينتظر جاهزيته."""
    if healthy():
        return True
    if (os.environ.get("KEMET_LOCAL_STT_AUTOSTART") or "").strip() != "1":
        return False
    command = server_command(language=language)
    if not command:
        return False
    try:
        subprocess.Popen(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("local server could not start: %s", type(exc).__name__)
        return False
    deadline = time.time() + SERVER_START_TIMEOUT
    while time.time() < deadline:
        if healthy():
            return True
        time.sleep(0.25)
    return False
