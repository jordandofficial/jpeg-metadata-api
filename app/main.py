
from fastapi import FastAPI
from app.database import Base, engine
from app import models
from app.routes import router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="JPEG Metadata API",
    version="0.1.0",
    description="REST API for storing JPEG images and metadata"
)

app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
