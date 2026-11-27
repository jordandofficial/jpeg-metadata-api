
from unittest.mock import patch
from fractions import Fraction
from types import SimpleNamespace

import pytest

from app.image_service import (
    gps_to_decimal,
    extract_metadata
)


def make_coordinate(degrees, minutes, seconds):
    """Create mock EXIF GPS coordinate values."""

    values = [
        SimpleNamespace(num=degrees, den=1),
        SimpleNamespace(num=minutes, den=1),
        SimpleNamespace(num=seconds, den=1)
    ]

    return SimpleNamespace(values=values)


def test_north_latitude():
    coordinates = make_coordinate(31, 19, 30)

    result = gps_to_decimal(coordinates, "N")

    assert result == pytest.approx(31.325)


def test_south_latitude():
    coordinates = make_coordinate(31, 19, 30)

    result = gps_to_decimal(coordinates, "S")

    assert result == pytest.approx(-31.325)


def test_east_longitude():
    coordinates = make_coordinate(89, 17, 24)

    result = gps_to_decimal(coordinates, "E")

    assert result == pytest.approx(89.29)


def test_west_longitude():
    coordinates = make_coordinate(89, 17, 24)

    result = gps_to_decimal(coordinates, "W")

    assert result == pytest.approx(-89.29)


def test_fractional_seconds():
    coordinates = SimpleNamespace(
        values=[
            SimpleNamespace(num=31, den=1),
            SimpleNamespace(num=19, den=1),
            SimpleNamespace(num=3, den=2)
        ]
    )

    result = gps_to_decimal(coordinates, "N")

    expected = 31 + 19 / 60 + 1.5 / 3600

    assert result == pytest.approx(expected)


def test_missing_metadata(tmp_path):
    image = tmp_path / "no_exif.jpg"
    image.write_bytes(b"\xff\xd8\xff" + b"test")

    with patch(
        "app.image_service.exifread.process_file",
        return_value={}
    ):
        result = extract_metadata(image)

    assert result == {
        "date_taken": None,
        "latitude": None,
        "longitude": None
    }


def test_datetime_original(tmp_path):
    image = tmp_path / "dated.jpg"
    image.write_bytes(b"\xff\xd8\xff" + b"test")

    tags = {
        "EXIF DateTimeOriginal": "2024:08:31 09:11:49"
    }

    with patch(
        "app.image_service.exifread.process_file",
        return_value=tags
    ):
        result = extract_metadata(image)

    assert result["date_taken"] == "2024:08:31 09:11:49"


def test_datetime_fallback(tmp_path):
    image = tmp_path / "fallback.jpg"
    image.write_bytes(b"\xff\xd8\xff" + b"test")

    tags = {
        "Image DateTime": "2023:05:10 12:30:00"
    }

    with patch(
        "app.image_service.exifread.process_file",
        return_value=tags
    ):
        result = extract_metadata(image)

    assert result["date_taken"] == "2023:05:10 12:30:00"


def test_complete_gps_metadata(tmp_path):
    image = tmp_path / "gps.jpg"
    image.write_bytes(b"\xff\xd8\xff" + b"test")

    tags = {
        "GPS GPSLatitude": make_coordinate(31, 19, 30),
        "GPS GPSLatitudeRef": "N",
        "GPS GPSLongitude": make_coordinate(89, 17, 24),
        "GPS GPSLongitudeRef": "W"
    }

    with patch(
        "app.image_service.exifread.process_file",
        return_value=tags
    ):
        result = extract_metadata(image)

    assert result["latitude"] == pytest.approx(31.325)
    assert result["longitude"] == pytest.approx(-89.29)


def test_incomplete_gps_metadata(tmp_path):
    image = tmp_path / "incomplete.jpg"
    image.write_bytes(b"\xff\xd8\xff" + b"test")

    tags = {
        "GPS GPSLatitude": make_coordinate(31, 19, 30),
        "GPS GPSLatitudeRef": "N"
    }

    with patch(
        "app.image_service.exifread.process_file",
        return_value=tags
    ):
        result = extract_metadata(image)

    assert result["latitude"] is None
    assert result["longitude"] is None


def test_invalid_gps_metadata(tmp_path):
    image = tmp_path / "invalid.jpg"
    image.write_bytes(b"\xff\xd8\xff" + b"test")

    tags = {
        "GPS GPSLatitude": make_coordinate(31, 19, 30),
        "GPS GPSLatitudeRef": "N",
        "GPS GPSLongitude": make_coordinate(89, 17, 24),
        "GPS GPSLongitudeRef": "W"
    }

    # Introduce an invalid denominator.
    tags["GPS GPSLatitude"].values[0].den = 0

    with patch(
        "app.image_service.exifread.process_file",
        return_value=tags
    ):
        result = extract_metadata(image)

    assert result["latitude"] is None
    assert result["longitude"] is None
