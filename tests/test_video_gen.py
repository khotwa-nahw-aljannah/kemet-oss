"""The video path: text safety, wrapping, and one real build.

The build test is skipped when ffmpeg is missing, so the suite still runs
on a machine without it.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import video_gen  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(
    not shutil.which("ffmpeg"), reason="ffmpeg is not installed here"
)


def test_the_ellipsis_never_reaches_the_font():
    """An ellipsis drew as an empty box on screen, so it is swapped out."""
    assert video_gen.clean_for_font("خطوة واحدة بس… ممكن") == "خطوة واحدة بس... ممكن"


def test_long_text_wraps_into_readable_lines():
    wrapped = video_gen._wrap_arabic("خطوة واحدة بس... ممكن توصلك للجنة")
    assert wrapped.count("\n") <= 3
    assert all(len(line) <= 24 for line in wrapped.split("\n"))


def test_a_reel_needs_a_picture():
    with pytest.raises(video_gen.VideoError):
        video_gen.build_reel([], Path("/tmp/none.mp4"))


@needs_ffmpeg
def test_a_reel_is_a_real_vertical_video(tmp_path):
    source = tmp_path / "frame.png"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "color=c=0x204060:s=768x1344:d=1",
         "-frames:v", "1", str(source)],
        check=True,
    )
    out = video_gen.build_reel(
        [source, source],
        tmp_path / "reel.mp4",
        seconds_per_picture=2.0,
        text="خطوة واحدة بس… ممكن توصلك للجنة",
    )
    assert out.exists() and out.stat().st_size > 1000
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert probe == "1080,1920"


def test_a_video_is_a_media_kind_the_app_can_deliver():
    """Without this the reel could be made and then refused at storage."""
    from app.media import MediaError, validate

    mp4 = b"\x00\x00\x00\x20ftypisom" + b"\x00" * 40
    validate("video", "video/mp4", mp4)
    with pytest.raises(MediaError):
        validate("video", "video/mp4", b"not a video at all")


def test_both_chat_adapters_can_send_a_video():
    from app.adapters.telegram import TelegramAdapter
    from app.adapters.whatsapp import WhatsAppAdapter

    assert "video" in TelegramAdapter.MEDIA_METHODS
    source = Path(WhatsAppAdapter.__module__ and
                  __import__("inspect").getsourcefile(WhatsAppAdapter)).read_text()
    assert '"video": "video"' in source


def test_the_video_routes_are_mounted():
    from app.main import app

    paths = app.openapi()["paths"]
    assert "/api/video/reel" in paths
    assert "/api/video/status" in paths
    assert "/api/conversations/{conversation_id}/video-draft" in paths


def test_a_video_request_is_recognised():
    assert video_gen.looks_like_video_request("اعملي فيديو عن الصبر")
    assert video_gen.looks_like_video_request("عايز ريلز عن رمضان")
    assert not video_gen.looks_like_video_request("الفيديو اللي عملته حلو")
    assert not video_gen.looks_like_video_request("اعمل صورة مسجد")


def test_the_video_switch_is_off_until_it_is_turned_on(monkeypatch):
    monkeypatch.delenv(video_gen.ENV_SWITCH, raising=False)
    assert not video_gen.enabled()
    monkeypatch.setenv(video_gen.ENV_SWITCH, "on")
    assert video_gen.enabled()


def test_the_route_and_the_job_share_one_build():
    """A reel must be built the same way wherever it starts."""
    import inspect

    from app import video_api

    source = inspect.getsource(video_api._build)
    assert "video_gen.build_from_prompts" in source


@needs_ffmpeg
def test_a_shorter_picture_setting_makes_a_shorter_reel(tmp_path):
    """Every segment must be cut at the length asked for, not the default.

    The crossfade offsets were computed from DEFAULT_SECONDS_PER_PICTURE, so
    a reel built with seconds_per_picture=2.0 asked to fade in a second
    clip at 3.4s inside a 2s clip: ffmpeg dropped everything but the first
    picture and the reel came out 2s long instead of 4.8s.
    """
    source = tmp_path / "frame.png"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", "color=c=0x204060:s=768x1344:d=1",
         "-frames:v", "1", str(source)],
        check=True,
    )
    out = video_gen.build_reel(
        [source, source, source],
        tmp_path / "reel.mp4",
        seconds_per_picture=2.0,
    )
    duration = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout.strip())
    # three 2s pictures, two 0.6s crossfades
    assert 4.2 <= duration <= 5.4, duration
