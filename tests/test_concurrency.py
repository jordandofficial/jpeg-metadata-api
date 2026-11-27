
import io
import hashlib
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import ImageBlob, ImageRecord
from app import routes
from app.main import app


@pytest.fixture
def environment(tmp_path, monkeypatch):
    """Isolated file-based SQLite database and blob storage."""

    database_path = tmp_path / "concurrency.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
            "timeout": 30
        }
    )

    Base.metadata.create_all(bind=engine)

    TestSession = sessionmaker(bind=engine)

    blob_dir = tmp_path / "blobs"
    temp_dir = tmp_path / "temp"

    blob_dir.mkdir()
    temp_dir.mkdir()

    monkeypatch.setattr(routes, "SessionLocal", TestSession)
    monkeypatch.setattr(routes, "STORAGE", blob_dir)
    monkeypatch.setattr(routes, "TEMP", temp_dir)

    yield TestSession, blob_dir

    engine.dispose()


def test_concurrent_identical_uploads(environment):
    """Simultaneous uploads must share one blob."""

    TestSession, blob_dir = environment

    number_of_uploads = 5
    barrier = Barrier(number_of_uploads)

    image_data = (
        b"\xff\xd8\xff"
        + b"concurrent-test-image" * 100
    )

    expected_digest = hashlib.blake2b(
        image_data
    ).hexdigest()

    def perform_upload(index):
        barrier.wait(timeout=15)

        with TestClient(app) as client:
            return client.post(
                "/api/v1/images",
                files={
                    "file": (
                        f"photo_{index}.jpg",
                        io.BytesIO(image_data),
                        "image/jpeg"
                    )
                }
            )

    with ThreadPoolExecutor(
        max_workers=number_of_uploads
    ) as executor:
        responses = list(
            executor.map(
                perform_upload,
                range(number_of_uploads)
            )
        )

    assert all(
        response.status_code == 201
        for response in responses
    ), [
        (response.status_code, response.text)
        for response in responses
    ]

    results = [
        response.json()
        for response in responses
    ]

    # Every upload creates a separate API record.
    record_ids = {
        result["id"]
        for result in results
    }

    assert len(record_ids) == number_of_uploads

    # Every record references the same blob.
    blob_ids = {
        result["blob_id"]
        for result in results
    }

    assert len(blob_ids) == 1

    # Every digest matches the uploaded bytes.
    assert all(
        result["digest"] == expected_digest
        for result in results
    )

    # Only one physical blob exists.
    stored_files = list(blob_dir.iterdir())

    assert len(stored_files) == 1
    assert stored_files[0].name == expected_digest
    assert stored_files[0].read_bytes() == image_data

    # Verify database records and references.
    with TestSession() as db:
        blobs = db.scalars(
            select(ImageBlob)
        ).all()

        records = db.scalars(
            select(ImageRecord)
        ).all()

        assert len(blobs) == 1
        assert len(records) == number_of_uploads

        assert all(
            record.blob_id == blobs[0].id
            for record in records
        )
