from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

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


FRONTEND_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend_dist"

if FRONTEND_DIST_DIR.is_dir():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    _dist_root = FRONTEND_DIST_DIR.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (_dist_root / full_path).resolve()
            if candidate.is_relative_to(_dist_root) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(_dist_root / "index.html")
