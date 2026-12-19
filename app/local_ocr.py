"""Read ordinary photographed text on the host, with no network call."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import lru_cache
import io
import os
import shutil
import subprocess

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_PIXELS = 20_000_000
TIMEOUT_SECONDS = 3.0
MAX_RECOVERY_ROWS = 5
COVERAGE_SECONDS = 6.0
PARTIAL_NOTE = "ده الجزء اللي قدرت أقراه. فيه سطور ما اتقرتش أو مش قادر أتأكد منها."
CROPPED_NOTE = "الصورة مقصوصة عند بعض السطور. ده الجزء اللي قدرت أقراه؛ باقي السطور ما اتقرتش."
CAUTIOUS_NOTE = "ده النص اللي قدرت أقراه من الصورة. راجع الأصل لو محتاج تتأكد إن كل السطور موجودة."


@dataclass(frozen=True)
class OCRRead:
    text: str = ""
    partial: bool = False
    clipped: bool = False



@lru_cache(maxsize=1)
def _engine() -> tuple[str, str] | None:
    binary = shutil.which("tesseract")
    if not binary:
        return None
    try:
        result = subprocess.run([binary, "--list-langs"], capture_output=True, text=True,
                                timeout=2, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    langs = set(result.stdout.splitlines())
    chosen = "+".join(lang for lang in ("ara", "eng") if lang in langs)
    return (binary, chosen) if chosen else None


def _png(image: Image.Image) -> bytes:
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _line_bands(page: Image.Image) -> list[tuple[int, int]]:
    """Independent rough evidence of text rows, not a proof of completeness."""
    width, height = page.size
    darkness = page.point(lambda grey: 255 if grey < 164 else 0)
    projection = darkness.resize((1, height), Image.Resampling.BOX)
    active = [y for y in range(height) if projection.getpixel((0, y)) >= 2]
    if not active:
        return []
    gap = max(5, min(14, width // 145))
    bands = [[active[0], active[0]]]
    for y in active[1:]:
        if y - bands[-1][1] <= gap:
            bands[-1][1] = y
        else:
            bands.append([y, y])
    return [(top, bottom + 1) for top, bottom in bands if bottom - top >= 5]


def _prepare(payload: bytes) -> tuple[bytes, list[bytes], int, bool]:
    if not payload or len(payload) > MAX_IMAGE_BYTES:
        return b"", [], 0, False
    try:
        with Image.open(io.BytesIO(payload), formats=("PNG", "JPEG", "WEBP", "TIFF")) as image:
            if image.width * image.height > MAX_PIXELS:
                return b"", [], 0, False
            page = ImageOps.grayscale(ImageOps.exif_transpose(image))
            page.thumbnail((2000, 2000))
            page = ImageOps.autocontrast(page)
            bands = _line_bands(page)
            crops = []
            clipped = False
            edge = max(2, min(5, min(page.size) // 160))
            for top, bottom in bands:
                strip = page.crop((0, max(0, top - 4), page.width, min(page.height, bottom + 4)))
                ink = ImageOps.invert(strip).point(lambda grey: 255 if grey > 115 else 0)
                bounds = ink.getbbox()
                if top <= edge or page.height - bottom <= edge or (
                    bounds and (bounds[0] <= edge or page.width - bounds[2] <= edge)
                ):
                    # Text reaching the image edge can be cut mid-word. Don't
                    # pass the OCR guesses from that band off as real words.
                    clipped = True
                    continue
                if len(crops) >= MAX_RECOVERY_ROWS:
                    continue
                if bounds:
                    strip = strip.crop((bounds[0], 0, bounds[2], strip.height))
                crops.append(_png(ImageOps.expand(strip, border=12, fill=255)))
            return _png(page), crops, len(bands), clipped
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return b"", [], 0, False


async def _recognize(config: tuple[str, str], prepared: bytes, psm: int, seconds: float) -> str:
    try:
        process = await asyncio.create_subprocess_exec(
            config[0], "stdin", "stdout", "-l", config[1], "--psm", str(psm),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        )
    except OSError:
        return ""
    try:
        output, _ = await asyncio.wait_for(process.communicate(prepared), timeout=seconds)
    except (asyncio.TimeoutError, asyncio.CancelledError) as error:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        await process.wait()
        if isinstance(error, asyncio.CancelledError):
            raise
        return ""
    if process.returncode:
        return ""
    return output.decode("utf-8", errors="replace").strip()[:8000]


async def read_page(payload: bytes) -> OCRRead:
    config = await asyncio.to_thread(_engine)
    if config is None:
        return OCRRead()
    prepared, crops, expected, clipped = await asyncio.to_thread(_prepare, payload)
    if not prepared:
        return OCRRead()
    loop = asyncio.get_running_loop()
    deadline = loop.time() + COVERAGE_SECONDS
    whole = "" if clipped else await _recognize(config, prepared, 6, TIMEOUT_SECONDS)
    lines = [line.strip() for line in whole.splitlines() if line.strip()]
    if not clipped and expected <= len(lines):
        return OCRRead(whole, partial=not expected)
    # The layout has more plausible rows than the full-page reader saw.
    # Let it try each row separately before exposing a potentially incomplete read.
    recovered: list[str] = []
    if clipped or expected <= MAX_RECOVERY_ROWS:
        for crop in crops:
            left = deadline - loop.time()
            if left <= 0:
                break
            value = await _recognize(config, crop, 7, min(1.25, left))
            if value:
                recovered.append(value)
    if not clipped and len(recovered) == expected:
        return OCRRead("\n".join(recovered))
    fragment = "\n".join(recovered) if len(recovered) > len(lines) else whole
    return OCRRead(fragment, partial=True, clipped=clipped)


async def read(payload: bytes) -> str:
    return (await read_page(payload)).text
