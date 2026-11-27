
# JPEG Metadata API

## Overview

The JPEG Metadata API is a RESTful application that allows users
to upload JPEG images, extract EXIF metadata, manage custom tags,
and identify duplicate images.

The application uses BLAKE2b hashing to identify identical files
and prevent redundant physical file storage. Each upload creates
an independent database record, even when the uploaded file
already exists.

## Technologies

- Python
- FastAPI
- SQLite
- SQLAlchemy
- ExifRead
- BLAKE2b
- Pytest
- Docker

## Features

- JPEG image uploads
- EXIF timestamp extraction
- GPS latitude and longitude extraction
- File size reporting
- Content-based file deduplication
- Independent image records
- Editable key-value tags
- Image record deletion
- Concurrent upload handling
- Persistent Docker storage
- Interactive OpenAPI documentation

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /health | Check API status |
| POST | /api/v1/images | Upload an image |
| GET | /api/v1/images | List image records |
| GET | /api/v1/images/{image_id} | Retrieve an image record |
| PATCH | /api/v1/images/{image_id} | Update image tags |
| DELETE | /api/v1/images/{image_id} | Delete an image record |
| GET | /api/v1/images/{image_id}/duplicates | Find duplicate records |

## Local Installation

Install the required dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the application:

```bash
python -m uvicorn app.main:app --reload
```

## Docker Deployment

Build the Docker image:

```bash
docker build -t jpeg-metadata-api .
```

Start the container with persistent storage:

```bash
docker run -d -p 8000:8000 \
  --name jpeg-metadata-api-container \
  --restart unless-stopped \
  -v jpeg-api-data:/app/data \
  -v jpeg-api-storage:/app/storage \
  jpeg-metadata-api
```

The Docker volumes preserve the database and uploaded images
when the container is replaced.

## API Documentation

Swagger UI:

http://localhost:8000/docs

Health endpoint:

http://localhost:8000/health

OpenAPI specification:

http://localhost:8000/openapi.json

A copy of the OpenAPI specification is included in openapi.json.

## Testing

Run the automated test suite:

```bash
python -m pytest --cov=app --cov-report=term-missing
```

The latest recorded test results were:

- 23 passing automated tests
- 98% line coverage
- Minimum required coverage: 70%

Tests cover image uploads, deduplication, metadata extraction,
tag management, record deletion, and concurrent uploads.

## Makefile

The Makefile provides the following commands:

- make install
- make test
- make coverage
- make build
- make run
- make start
- make stop
- make logs

## Data Management

Identical JPEG files share a single physical image blob.
Each upload maintains an independent database record and
its own custom tags.

Deleting an image record does not delete the shared image
blob or affect other records referencing that blob.

Missing EXIF metadata is represented using null values
in API responses.
