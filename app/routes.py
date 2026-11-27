
import hashlib
import json
import os
import tempfile
from pathlib import Path

from fastapi import (
    APIRouter, UploadFile, File, Form,
    HTTPException
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.database import SessionLocal, BASE_DIR
from app.models import ImageBlob, ImageRecord, ImageTag
from app.schemas import ImageResponse, TagUpdate
from app.image_service import extract_metadata

router = APIRouter(
    prefix="/api/v1/images",
    tags=["Images"]
)

STORAGE = BASE_DIR / "storage" / "blobs"
TEMP = BASE_DIR / "storage" / "temp"

STORAGE.mkdir(parents=True, exist_ok=True)
TEMP.mkdir(parents=True, exist_ok=True)


def serialize_record(record):
    return {
        "id": record.id,
        "filename": record.filename,
        "size_bytes": record.blob.size,
        "digest": record.blob.digest,
        "blob_id": record.blob_id,
        "date_taken": record.date_taken,
        "latitude": record.latitude,
        "longitude": record.longitude,
        "tags": {
            tag.key: tag.value
            for tag in record.tags
        }
    }


def get_record(db, image_id):
    record = db.scalar(
        select(ImageRecord)
        .options(
            selectinload(ImageRecord.blob),
            selectinload(ImageRecord.tags)
        )
        .where(ImageRecord.id == image_id)
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Image record not found"
        )

    return record


def parse_tags(raw_tags):
    try:
        tags = json.loads(raw_tags)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=422,
            detail="Tags must be valid JSON"
        )

    if not isinstance(tags, dict) or not all(
        isinstance(k, str) and isinstance(v, str)
        for k, v in tags.items()
    ):
        raise HTTPException(
            status_code=422,
            detail="Tags must be a JSON object of strings"
        )

    return tags


@router.post(
    "",
    status_code=201,
    response_model=ImageResponse
)
def upload_image(
    file: UploadFile = File(...),
    tags: str = Form("{}")
):
    parsed_tags = parse_tags(tags)
    digest = hashlib.blake2b()
    size = 0
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            dir=TEMP, delete=False
        ) as temporary:
            temp_path = Path(temporary.name)

            header = file.file.read(3)

            if header != b"\xff\xd8\xff":
                raise HTTPException(
                    status_code=400,
                    detail="Only JPEG files are accepted"
                )

            temporary.write(header)
            digest.update(header)
            size += len(header)

            while chunk := file.file.read(1024 * 1024):
                temporary.write(chunk)
                digest.update(chunk)
                size += len(chunk)

        file_digest = digest.hexdigest()
        final_path = STORAGE / file_digest

        metadata = extract_metadata(temp_path)

        # Create the shared blob without overwriting it.
        try:
            os.link(temp_path, final_path)
        except FileExistsError:
            pass

        with SessionLocal() as db:
            blob = db.scalar(
                select(ImageBlob).where(
                    ImageBlob.digest == file_digest
                )
            )

            if blob is None:
                try:
                    with db.begin_nested():
                        blob = ImageBlob(
                            digest=file_digest,
                            path=str(final_path),
                            size=size
                        )
                        db.add(blob)
                        db.flush()
                except IntegrityError:
                    blob = db.scalar(
                        select(ImageBlob).where(
                            ImageBlob.digest == file_digest
                        )
                    )

            if blob is None:
                raise HTTPException(
                    status_code=503,
                    detail="Could not resolve image blob"
                )

            record = ImageRecord(
                filename=file.filename or "unnamed.jpg",
                blob=blob,
                date_taken=metadata["date_taken"],
                latitude=metadata["latitude"],
                longitude=metadata["longitude"]
            )

            record.tags = [
                ImageTag(key=k, value=v)
                for k, v in parsed_tags.items()
            ]

            db.add(record)
            db.commit()

            saved = get_record(db, record.id)
            return serialize_record(saved)

    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        file.file.close()


@router.get(
    "",
    response_model=list[ImageResponse]
)
def list_images():
    with SessionLocal() as db:
        records = db.scalars(
            select(ImageRecord)
            .options(
                selectinload(ImageRecord.blob),
                selectinload(ImageRecord.tags)
            )
            .order_by(ImageRecord.id)
        ).all()

        return [
            serialize_record(record)
            for record in records
        ]


@router.get(
    "/{image_id}",
    response_model=ImageResponse
)
def retrieve_image(image_id: int):
    with SessionLocal() as db:
        record = get_record(db, image_id)
        return serialize_record(record)


@router.get(
    "/{image_id}/duplicates",
    response_model=list[ImageResponse]
)
def find_duplicates(image_id: int):
    with SessionLocal() as db:
        original = get_record(db, image_id)

        records = db.scalars(
            select(ImageRecord)
            .options(
                selectinload(ImageRecord.blob),
                selectinload(ImageRecord.tags)
            )
            .where(
                ImageRecord.blob_id == original.blob_id,
                ImageRecord.id != image_id
            )
            .order_by(ImageRecord.id)
        ).all()

        return [
            serialize_record(record)
            for record in records
        ]


@router.patch(
    "/{image_id}",
    response_model=ImageResponse
)
def update_tags(image_id: int, update: TagUpdate):
    with SessionLocal() as db:
        record = get_record(db, image_id)

        # Replace this record's tags, not the blob's.
        record.tags.clear()
        db.flush()

        record.tags = [
            ImageTag(key=k, value=v)
            for k, v in update.tags.items()
        ]

        db.commit()

        saved = get_record(db, image_id)
        return serialize_record(saved)


@router.delete("/{image_id}", status_code=204)
def delete_image(image_id: int):
    with SessionLocal() as db:
        record = get_record(db, image_id)

        db.delete(record)
        db.commit()

        # The physical blob is deliberately preserved.
        return None
