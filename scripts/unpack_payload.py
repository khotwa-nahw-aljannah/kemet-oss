"""Unpack the deploy payload inside the image build.

The payload is one gzip archive holding the app tree as a zip. No base64 in
the build at all: the old chunks2 pipeline produced a stream with a stray
character and failed every build (2026-12-16).
"""

from __future__ import annotations

import gzip
import io
import sys
import zipfile

PAYLOAD = "/tmp/kemet-payload.tgz"
TARGET = "/tmp/x"


def main() -> int:
    try:
        raw = open(PAYLOAD, "rb").read()
    except OSError as exc:
        print("payload missing: " + str(exc), file=sys.stderr)
        return 2
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    archive = zipfile.ZipFile(io.BytesIO(raw))
    bad = archive.testzip()
    if bad:
        print("corrupt member in payload: " + bad, file=sys.stderr)
        return 4
    archive.extractall(TARGET)
    print("payload unpacked: " + str(len(archive.namelist())) + " files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
