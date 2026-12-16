from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import logger
from app.database.session import init_db
from app.services.ocr.ocr_service import ocr_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing VeritasDoc AI database and directories...")
    settings.uploads_path.mkdir(parents=True, exist_ok=True)
    settings.processed_path.mkdir(parents=True, exist_ok=True)
    init_db()
    logger.info(
        "Backend ready | LLM=%s | OCR=%s | MaxWorkers=%d",
        settings.active_llm_provider(),
        "ready" if ocr_service.is_available() else "unavailable",
        settings.MAX_PARALLEL_WORKERS,
    )
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="PS3 Document Intelligence & Traceable Summarization Platform API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "llm_provider": settings.active_llm_provider(),
        "ocr_available": ocr_service.is_available(),
        "max_parallel_workers": settings.MAX_PARALLEL_WORKERS,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
    }
