
import io
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app import models, routes
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated database and storage for each test."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    Base.metadata.create_all(bind=engine)

    TestSession = sessionmaker(bind=engine)

    monkeypatch.setattr(routes, "SessionLocal", TestSession)

    blob_dir = tmp_path / "blobs"
    temp_dir = tmp_path / "temp"

    blob_dir.mkdir()
    temp_dir.mkdir()

    monkeypatch.setattr(routes, "STORAGE", blob_dir)
    monkeypatch.setattr(routes, "TEMP", temp_dir)

    with TestClient(app) as test_client:
        yield test_client

    engine.dispose()


def jpeg_bytes():
    """Minimal JPEG-like bytes for endpoint testing."""
    return b"\xff\xd8\xff" + b"test-image-content"


def upload(client, name="photo.jpg", tags="{}"):
    return client.post(
        "/api/v1/images",
        files={
            "file": (name, io.BytesIO(jpeg_bytes()), "image/jpeg")
        },
        data={"tags": tags}
    )


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_upload_image(client):
    response = upload(client)

    assert response.status_code == 201

    data = response.json()

    assert data["id"] == 1
    assert data["filename"] == "photo.jpg"
    assert data["size_bytes"] == len(jpeg_bytes())
    assert data["blob_id"] == 1


def test_reject_invalid_image(client):
    response = client.post(
        "/api/v1/images",
        files={
            "file": ("bad.txt", b"not-a-jpeg", "text/plain")
        }
    )

    assert response.status_code == 400


def test_deduplication(client):
    first = upload(client, "first.jpg")
    second = upload(client, "second.jpg")

    assert first.status_code == 201
    assert second.status_code == 201

    a = first.json()
    b = second.json()

    assert a["id"] != b["id"]
    assert a["blob_id"] == b["blob_id"]
    assert a["digest"] == b["digest"]

    duplicates = client.get(
        f"/api/v1/images/{a['id']}/duplicates"
    )

    assert duplicates.status_code == 200
    assert len(duplicates.json()) == 1


def test_list_images(client):
    upload(client)
    upload(client)

    response = client.get("/api/v1/images")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_retrieve_image(client):
    created = upload(client).json()

    response = client.get(
        f"/api/v1/images/{created['id']}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_update_tags(client):
    created = upload(client).json()

    response = client.patch(
        f"/api/v1/images/{created['id']}",
        json={
            "tags": {
                "category": "technology",
                "device": "Lenovo"
            }
        }
    )

    assert response.status_code == 200
    assert response.json()["tags"] == {
        "category": "technology",
        "device": "Lenovo"
    }


def test_independent_tags(client):
    first = upload(client).json()
    second = upload(client).json()

    client.patch(
        f"/api/v1/images/{first['id']}",
        json={"tags": {"category": "first"}}
    )

    unchanged = client.get(
        f"/api/v1/images/{second['id']}"
    )

    assert unchanged.json()["tags"] == {}


def test_delete_preserves_blob(client, tmp_path):
    first = upload(client).json()
    second = upload(client).json()

    response = client.delete(
        f"/api/v1/images/{first['id']}"
    )

    assert response.status_code == 204

    missing = client.get(
        f"/api/v1/images/{first['id']}"
    )
    assert missing.status_code == 404

    remaining = client.get(
        f"/api/v1/images/{second['id']}"
    )
    assert remaining.status_code == 200


def test_invalid_tags(client):
    response = upload(
        client,
        tags='{"category": 123}'
    )

    assert response.status_code == 422


def test_missing_record(client):
    response = client.get("/api/v1/images/999")

    assert response.status_code == 404
