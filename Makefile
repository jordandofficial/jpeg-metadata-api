
.PHONY: install test coverage build run stop start logs

IMAGE_NAME = jpeg-metadata-api
CONTAINER_NAME = jpeg-metadata-api-container

install:
	python -m pip install -r requirements.txt

test:
	python -m pytest tests/ --cov=app --cov-report=term-missing --cov-fail-under=70

coverage:
	python -m pytest --cov=app --cov-report=html

build:
	docker build -t $(IMAGE_NAME) .

run:
	docker run -d -p 8000:8000 --name $(CONTAINER_NAME) --restart unless-stopped -v jpeg-api-data:/app/data -v jpeg-api-storage:/app/storage $(IMAGE_NAME)

stop:
	docker stop $(CONTAINER_NAME)

start:
	docker start $(CONTAINER_NAME)

logs:
	docker logs $(CONTAINER_NAME)
