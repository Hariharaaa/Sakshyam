import os
import sys
import tempfile
from pathlib import Path

# Isolated SQLite DB for tests; never touches Supabase. LLM off so tests are free and deterministic.
_tmp = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.as_posix()}"
os.environ["LLM_ENABLED"] = "false"
os.environ["INGEST_ENABLED"] = "false"
os.environ["TRUST_MODE"] = "local"  # tests never call the real Supabase
os.environ["ADMIN_TOKEN"] = ""      # empty -> localhost-only mode (TestClient counts as local)
os.environ["REVIEWER_TOKEN"] = ""
os.environ["BACKEND_STORE"] = "local"  # tests never write to the real Supabase
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def seeded():
    from scripts.seed_mock import seed
    return seed(reset=True)


@pytest.fixture(scope="session")
def client(seeded):
    from app.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db(seeded):
    from app.db import SessionLocal
    s = SessionLocal()
    yield s
    s.close()
