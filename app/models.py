
from sqlalchemy import (
    Column, Integer, String, Float, ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base


class ImageBlob(Base):
    __tablename__ = "image_blobs"

    id = Column(Integer, primary_key=True)
    digest = Column(String, unique=True, nullable=False)
    path = Column(String, nullable=False)
    size = Column(Integer, nullable=False)

    records = relationship(
        "ImageRecord", back_populates="blob"
    )


class ImageRecord(Base):
    __tablename__ = "image_records"

    id = Column(Integer, primary_key=True)
    filename = Column(String, nullable=False)
    blob_id = Column(
        Integer,
        ForeignKey("image_blobs.id"),
        nullable=False
    )
    date_taken = Column(String, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    blob = relationship(
        "ImageBlob", back_populates="records"
    )
    tags = relationship(
        "ImageTag",
        back_populates="record",
        cascade="all, delete-orphan"
    )


class ImageTag(Base):
    __tablename__ = "image_tags"

    id = Column(Integer, primary_key=True)
    record_id = Column(
        Integer,
        ForeignKey("image_records.id"),
        nullable=False
    )
    key = Column(String, nullable=False)
    value = Column(String, nullable=False)

    record = relationship(
        "ImageRecord", back_populates="tags"
    )

    __table_args__ = (
        UniqueConstraint(
            "record_id", "key",
            name="uq_record_tag_key"
        ),
    )
