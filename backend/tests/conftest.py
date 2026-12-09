import os
from pathlib import Path
import tempfile
import pytest
from fastapi.testclient import TestClient

TMP_DIR = Path(tempfile.mkdtemp(prefix="docudetect_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DIR / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(TMP_DIR / "uploads")
os.environ["REPORT_DIR"] = str(TMP_DIR / "reports")
os.environ["MODEL_DIR"] = str(TMP_DIR / "models")
os.environ["RAG_INDEX_DIR"] = str(TMP_DIR / "rag_index")
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-characters-long"
os.environ["LLM_PROVIDER"] = "none"

from app.db.session import init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    init_db()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
