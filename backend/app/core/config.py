from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "VeritasDoc AI — Document Intelligence Platform"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
    CORS_ORIGIN_REGEX: str = r"^https://.*\.(vercel\.app|insforge\.site|insforge\.app)$"

    # Database
    DATABASE_URL: str = f"sqlite:///{(ROOT_DIR / 'data' / 'doc_intelligence.db').as_posix()}"

    # Workers & Cache
    USE_CELERY: bool = False
    REDIS_URL: str = "redis://localhost:6379/0"
    MAX_PARALLEL_WORKERS: int = 4
    JOB_MAX_RETRIES: int = 2

    # Storage & Limits
    STORAGE_BACKEND: str = "local"
    DATA_DIR: str = str(ROOT_DIR / "data")
    MAX_UPLOAD_SIZE_MB: int = 200
    ALLOWED_EXTENSIONS: str = ".pdf,.docx,.txt,.csv"

    # OCR
    OCR_ENGINE: str = "auto"
    OCR_MIN_TEXT_THRESHOLD: int = 40
    OCR_DPI: int = 150

    # Embeddings & Retrieval
    EMBEDDING_PROVIDER: str = "local-svd"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIM: int = 256
    HYBRID_RRF_K: int = 60
    TOP_K_RETRIEVAL: int = 8
    EVIDENCE_MIN_SCORE: float = 0.012

    # LLM
    LLM_PROVIDER: str = "auto"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1"

    # Targets
    QA_RESPONSE_TIME_TARGET_SECONDS: float = 30.0

    @property
    def data_path(self) -> Path:
        p = Path(self.DATA_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def uploads_path(self) -> Path:
        p = self.data_path / "uploads"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def processed_path(self) -> Path:
        p = self.data_path / "processed"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def sample_dataset_path(self) -> Path:
        p = self.data_path / "sample_dataset"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {ext.strip().lower() for ext in self.ALLOWED_EXTENSIONS.split(",") if ext.strip()}

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def active_llm_provider(self) -> str:
        if self.LLM_PROVIDER != "auto":
            return self.LLM_PROVIDER
        if self.GEMINI_API_KEY:
            return "gemini"
        if self.OPENAI_API_KEY:
            return "openai"
        return "local-synthesizer"


settings = Settings()
