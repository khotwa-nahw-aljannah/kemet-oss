"""Turn KEMET's pictures into a vertical video, for free, with ffmpeg.

There is no free text-to-video model to call: Workers AI lists no video
model at all (checked 10 Dec 2026), and Pollinations serves images and
text only. What is free and unlimited is motion on stills, which is what
most of the short religious videos on his channel already are: a picture
that slowly pushes in, a soft cut, a line of Arabic, his own recitation
under it.

Everything here is local ffmpeg, so a reel costs nothing and has no
watermark. Arabic is drawn through harfbuzz, which this ffmpeg build has,
so the letters join and read correctly instead of coming out disconnected.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

ENV_SWITCH = "KEMET_VIDEO_GEN"
VIDEO_VERBS = ("فيديو", "ريلز", "ريل", "مونتاج", "كليب", "فيديو قصير")
VIDEO_NOUNS = ("فيديو", "ريلز", "ريل", "شورت", "كليب", "مونتاج")
VIDEO_NOT_REQUESTS = ("فيديو موجود", "الفيديو اللي", "شوف الفيديو")

REEL_SIZE = (1080, 1920)
REEL_FPS = 30
DEFAULT_SECONDS_PER_PICTURE = 4.0
DEFAULT_FADE = 0.6
# Noto Sans Arabic ships with the image and shapes correctly through
# harfbuzz; a font without Arabic would draw empty boxes.
ARABIC_FONTS = (
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


class VideoError(Exception):
    """ffmpeg is missing, or it refused to build the reel."""


def _setting(settings: object, name: str, default: object = None) -> object:
    if settings is not None:
        value = getattr(settings, name, None)
        if value not in (None, ""):
            return value
    return default


def enabled(settings: object = None) -> bool:
    raw = _setting(settings, "video_gen", os.environ.get(ENV_SWITCH, ""))
    return str(raw or "").strip().lower() in {"on", "true", "1", "yes"}


def looks_like_video_request(text: str | None) -> bool:
    """Does this message ask for a video to be made?

    Conservative on purpose: a missed request costs one more message, a
    wrong one starts a minute of drawing and cutting nobody asked for.
    """
    lowered = (text or "").strip().lower()
    if len(lowered) < 6:
        return False
    if any(marker in lowered for marker in VIDEO_NOT_REQUESTS):
        return False
    return any(verb in lowered for verb in VIDEO_VERBS) and any(
        noun in lowered for noun in VIDEO_NOUNS
    )


async def build_from_prompts(
    prompts: list[str],
    *,
    text: str = "",
    seconds_per_picture: float = DEFAULT_SECONDS_PER_PICTURE,
    settings: object = None,
) -> tuple[bytes, list[str]]:
    """Draw every picture at reel shape, then cut the reel.

    This is the one implementation: the HTTP route and any background job
    call it, so a reel is built the same way wherever it starts.
    """
    from app import image_gen

    captions: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        pictures: list[Path] = []
        for index, prompt in enumerate(prompts):
            generated, spec = await image_gen.generate_for_text(
                prompt, vertical=True, settings=settings
            )
            path = Path(tmp) / f"p{index:02d}.jpg"
            path.write_bytes(generated.data)
            pictures.append(path)
            captions.append(spec.caption_ar)
        out = build_reel(
            pictures,
            Path(tmp) / "reel.mp4",
            seconds_per_picture=seconds_per_picture,
            text=text,
        )
        return out.read_bytes(), captions


def ffmpeg_path() -> str | None:
    return shutil.which("ffmpeg")


def arabic_font() -> str | None:
    for path in ARABIC_FONTS:
        if Path(path).exists():
            return path
    return None


def _run(command: list[str]) -> None:
    try:
        subprocess.run(
            command,
            check=True,
            timeout=300,
            capture_output=True,
        )
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or b"").decode("utf-8", "replace")[-400:]
        raise VideoError(f"ffmpeg refused: {' '.join(detail.split())}") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VideoError(f"ffmpeg did not finish: {type(exc).__name__}") from exc


def _segment(
    picture: Path,
    out: Path,
    *,
    seconds: float,
    zoom_in: bool,
) -> None:
    """One picture, slowly pushed in or pulled out, at reel size."""
    width, height = REEL_SIZE
    frames = max(int(seconds * REEL_FPS), 2)
    # Upscale first: zoompan on a small source jitters, on a big one it
    # glides. 0.0006 a frame is about a 7 percent push over four seconds.
    step = 0.0006 if zoom_in else -0.0006
    start = "1.0" if zoom_in else "1.08"
    zoom = f"'{start}+{step}*on'" if zoom_in else f"'{start}{step}*on'"
    filter_chain = (
        f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
        f"crop={width * 2}:{height * 2},"
        f"zoompan=z={zoom}:d={frames}"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":s={width}x{height}:fps={REEL_FPS},"
        f"format=yuv420p"
    )
    _run([
        ffmpeg_path() or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(picture),
        "-vf", filter_chain,
        "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        str(out),
    ])


def _join(
    segments: list[Path], out: Path, *, fade: float, seconds: float
) -> None:
    """Crossfade the segments into one clip."""
    if len(segments) == 1:
        shutil.copyfile(segments[0], out)
        return
    command = [ffmpeg_path() or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for segment in segments:
        command += ["-i", str(segment)]
    parts: list[str] = []
    current = "[0:v]"
    offset = 0.0
    for index in range(1, len(segments)):
        offset += seconds - fade
        label = f"[v{index}]"
        parts.append(
            f"{current}[{index}:v]xfade=transition=fade:duration={fade}"
            f":offset={offset:.3f}{label}"
        )
        current = label
    command += [
        "-filter_complex", ";".join(parts),
        "-map", current,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        str(out),
    ]
    _run(command)


# Characters the Arabic font may not carry: an ellipsis drew as an empty
# box on screen, which looks broken in a video that will be published.
FONT_SWAPS = {
    "\u2026": "...",
    "\u2014": "-",
    "\u2013": "-",
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
}


def clean_for_font(text: str) -> str:
    for bad, good in FONT_SWAPS.items():
        text = text.replace(bad, good)
    return " ".join(text.split())


def _wrap_arabic(text: str, per_line: int = 22) -> str:
    words = text.split()
    lines: list[str] = []
    line = ""
    for word in words:
        if len(line) + len(word) + 1 > per_line and line:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        lines.append(line)
    return "\n".join(lines[:4])


def _draw_text(video: Path, out: Path, text: str) -> None:
    """A line of Arabic, shaped, low in the frame, with a soft shadow."""
    font = arabic_font()
    if font is None:
        shutil.copyfile(video, out)
        return
    wrapped = _wrap_arabic(clean_for_font(text))
    escaped = (
        wrapped.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\u2019")
        .replace("%", "\\%")
    )
    drawtext = (
        f"drawtext=fontfile={font}:text='{escaped}'"
        f":fontcolor=white:fontsize=58:line_spacing=18"
        f":shadowcolor=black@0.65:shadowx=2:shadowy=3"
        f":x=(w-text_w)/2:y=h-text_h-320"
    )
    _run([
        ffmpeg_path() or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video),
        "-vf", drawtext,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        str(out),
    ])


def _add_audio(video: Path, audio: Path, out: Path) -> None:
    _run([
        ffmpeg_path() or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        str(out),
    ])


def _faststart(video: Path, out: Path) -> None:
    _run([
        ffmpeg_path() or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video),
        "-c", "copy", "-movflags", "+faststart",
        str(out),
    ])


def build_reel(
    pictures: list[Path],
    out: Path,
    *,
    seconds_per_picture: float = DEFAULT_SECONDS_PER_PICTURE,
    text: str = "",
    audio: Path | None = None,
) -> Path:
    """Build one vertical reel from pictures. Returns the file it wrote."""
    if not ffmpeg_path():
        raise VideoError("ffmpeg is not installed, so no video can be made.")
    if not pictures:
        raise VideoError("A reel needs at least one picture.")
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        segments: list[Path] = []
        for index, picture in enumerate(pictures):
            segment = work / f"s{index:02d}.mp4"
            _segment(
                Path(picture),
                segment,
                seconds=seconds_per_picture,
                zoom_in=index % 2 == 0,
            )
            segments.append(segment)
        joined = work / "joined.mp4"
        _join(
            segments,
            joined,
            fade=min(DEFAULT_FADE, seconds_per_picture / 3),
            seconds=seconds_per_picture,
        )
        current = joined
        if text.strip():
            titled = work / "titled.mp4"
            _draw_text(current, titled, text.strip())
            current = titled
        if audio is not None and Path(audio).exists():
            final = work / "final.mp4"
            _add_audio(current, Path(audio), final)
            current = final
        # Move the index to the front of the file. WhatsApp and the short
        # video apps start playing a file whose index is at the end before
        # they know its length, and a reel that stalls on upload looks
        # broken on his phone.
        _faststart(current, out)
    return out


def status() -> dict[str, object]:
    """What the video path can honestly say about itself."""
    return {
        "ffmpeg": bool(ffmpeg_path()),
        "arabic_font": arabic_font(),
        "size": f"{REEL_SIZE[0]}x{REEL_SIZE[1]}",
        "motion": "slow push in and pull out on each picture, crossfade between",
        "audio": "any file he gives it, trimmed to the video",
        "free_limits": "local ffmpeg: unlimited, no watermark, no account",
        "cannot": [
            "real movement inside the picture (a person walking, water flowing)",
            "a voice or a script read aloud by itself",
            "anything over the length of his pictures allow",
        ],
    }
