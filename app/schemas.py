
from pydantic import BaseModel, Field


class TagUpdate(BaseModel):
    tags: dict[str, str] = Field(
        description="Key-value tags for this image record"
    )


class ImageResponse(BaseModel):
    id: int
    filename: str
    size_bytes: int
    digest: str
    blob_id: int
    date_taken: str | None
    latitude: float | None
    longitude: float | None
    tags: dict[str, str]
