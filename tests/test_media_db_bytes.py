"""The picture survives a deploy: bytes live in the row, not only on disk.

Every deploy started a container with an empty data directory, so an image
the owner had already seen answered 410 "unreadable".
"""

import uuid

import pytest
from sqlalchemy import text

from app import media


async def _owner(db_session):
    owner_id = uuid.uuid4()
    await db_session.execute(
        text("INSERT INTO kemet_users (id, email) VALUES (:i, :e)"),
        {"i": owner_id, "e": f"m-{owner_id.hex[:6]}@example.com"},
    )
    await db_session.commit()
    return owner_id


async def _store(db_session, tmp_path, data=b"\xff\xd8\xff\xe0" + b"x" * 200):
    store = media.MediaStore(db_session, data_dir=str(tmp_path))
    return await store.save(
        owner_id=await _owner(db_session),
        kind="image",
        filename="x.jpg",
        mime_type="image/jpeg",
        data=data,
    )


async def test_the_bytes_are_read_back_after_the_file_is_gone(db_session, tmp_path):
    record = await _store(db_session, tmp_path)
    (media.media_directory(str(tmp_path)) / record["storage_name"]).unlink()

    store = media.MediaStore(db_session, data_dir=str(tmp_path))
    _, data = await store.read(owner_id=record["owner_id"],
                               media_id=record["id"],
                               expected_sha256=record["sha256"])
    assert data.startswith(b"\xff\xd8\xff")


async def test_an_oversized_file_is_not_put_in_the_row(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(media, "MAX_DB_BYTES", 10)
    record = await _store(db_session, tmp_path)
    stored = (await db_session.execute(
        text("SELECT data FROM public.kemet_media_files WHERE id = :i"),
        {"i": record["id"]},
    )).scalar()
    assert stored is None


async def test_a_missing_row_is_an_honest_error_not_a_crash(db_session, tmp_path):
    store = media.MediaStore(db_session, data_dir=str(tmp_path))
    with pytest.raises(media.MediaError):
        await store.read(owner_id=uuid.uuid4(), media_id=uuid.uuid4(),
                         expected_sha256=None)
