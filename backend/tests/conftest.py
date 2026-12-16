import os
import sys
from pathlib import Path

os.environ["DISABLE_SQLALCHEMY_CEXT"] = "1"

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))


@pytest.fixture(scope="session")
def test_env(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("veritasdoc_test")
    db_file = tmp_dir / "test.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    os.environ["DATA_DIR"] = str(tmp_dir / "data")
    os.environ["LLM_PROVIDER"] = "local-synthesizer"
    os.environ["USE_CELERY"] = "false"

    from app.core.config import settings
    settings.DATABASE_URL = os.environ["DATABASE_URL"]
    settings.DATA_DIR = os.environ["DATA_DIR"]
    settings.LLM_PROVIDER = "local-synthesizer"

    from app.database.session import init_db
    init_db()
    return tmp_dir


@pytest.fixture(scope="session")
def client(test_env):
    from app.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db_session(test_env):
    from app.database.session import SessionLocal
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
