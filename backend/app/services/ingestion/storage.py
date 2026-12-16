from abc import ABC, abstractmethod
from pathlib import Path
import uuid
from app.core.config import settings
from app.core.security import sanitize_filename


class StorageBackend(ABC):
    @abstractmethod
    def save_bytes(self, collection_id: str, filename: str, content: bytes) -> str:
        pass

    @abstractmethod
    def read_bytes(self, storage_path: str) -> bytes:
        pass

    @abstractmethod
    def delete(self, storage_path: str) -> None:
        pass


class LocalStorageBackend(StorageBackend):
    """Local filesystem storage with collection-level isolation and safe path resolution."""

    def __init__(self, root_dir: Path):
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def save_bytes(self, collection_id: str, filename: str, content: bytes) -> str:
        safe_col = sanitize_filename(collection_id)
        safe_name = sanitize_filename(filename)
        col_dir = (self.root_dir / safe_col).resolve()
        if not str(col_dir).startswith(str(self.root_dir)):
            raise ValueError("Invalid collection directory path.")
        col_dir.mkdir(parents=True, exist_ok=True)
        unique_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
        target = (col_dir / unique_name).resolve()
        target.write_bytes(content)
        return str(target)

    def read_bytes(self, storage_path: str) -> bytes:
        return Path(storage_path).read_bytes()

    def delete(self, storage_path: str) -> None:
        p = Path(storage_path)
        if p.exists() and p.is_file():
            p.unlink()


def get_storage_backend() -> StorageBackend:
    # Extensible hook for S3 / GCS / Azure Blob backends via STORAGE_BACKEND env var
    return LocalStorageBackend(settings.uploads_path)
