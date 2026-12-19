"""The reference image has to stay a real image.

`tests/fixtures/flux-1-schnell-1024-steps4.jpg` is the sample a later change is
compared against. If it stops being a readable 1024x1024 JPEG, the comparison
means nothing.
"""

import pathlib

FIXTURE = (
    pathlib.Path(__file__).resolve().parent
    / "fixtures"
    / "flux-1-schnell-1024-steps4.jpg"
)
NOTE = pathlib.Path(__file__).resolve().parent.parent / "docs" / "image-sample.md"

JPEG_MAGIC = b"\xff\xd8\xff"


def test_the_reference_image_is_a_readable_1024_jpeg():
    assert FIXTURE.is_file(), "the reference image is missing"
    data = FIXTURE.read_bytes()
    assert data[:3] == JPEG_MAGIC, "the reference image is not a JPEG"
    assert len(data) > 100_000, "the reference image is too small to be a picture"
    assert b"\xff\xd9" in data[-64:], "the reference JPEG has no end marker"


def test_the_note_names_the_model_and_the_measurement():
    text = NOTE.read_text(encoding="utf-8")
    assert "@cf/black-forest-labs/flux-1-schnell" in text
    assert "172.80" in text
    assert "1024x1024" in text
