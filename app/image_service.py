
import exifread


def gps_to_decimal(coordinates, reference):
    """Convert EXIF GPS coordinates into decimal degrees."""

    degrees, minutes, seconds = coordinates.values

    def convert(value):
        return float(value.num) / float(value.den)

    decimal = (
        convert(degrees)
        + convert(minutes) / 60
        + convert(seconds) / 3600
    )

    if str(reference) in ("S", "W"):
        decimal = -decimal

    return decimal


def extract_metadata(image_path):
    """Extract EXIF date/time and GPS coordinates."""

    with open(image_path, "rb") as image:
        tags = exifread.process_file(image, details=False)

    date_taken = tags.get("EXIF DateTimeOriginal")
    if date_taken is None:
        date_taken = tags.get("Image DateTime")

    latitude = None
    longitude = None

    lat = tags.get("GPS GPSLatitude")
    lat_ref = tags.get("GPS GPSLatitudeRef")
    lon = tags.get("GPS GPSLongitude")
    lon_ref = tags.get("GPS GPSLongitudeRef")

    if all((lat, lat_ref, lon, lon_ref)):
        try:
            latitude = gps_to_decimal(lat, lat_ref)
            longitude = gps_to_decimal(lon, lon_ref)
        except (
            ValueError,
            TypeError,
            ZeroDivisionError,
            AttributeError
        ):
            latitude = None
            longitude = None

    return {
        "date_taken": str(date_taken) if date_taken else None,
        "latitude": latitude,
        "longitude": longitude
    }
