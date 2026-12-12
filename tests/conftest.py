"""
Test setup.

Every test runs against throwaway copies: its own SQLite database, a copy of the
ChromaDB knowledge base and a copy of data/raw. The real data is never touched.
Gemini is replaced by a fake, so these tests need no API key and use no quota.
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

_WORK = Path(tempfile.mkdtemp(prefix="consumerguard_test_"))
shutil.copytree(PROJECT_ROOT / "data" / "raw", _WORK / "raw")
shutil.copytree(PROJECT_ROOT / "data" / "chroma_db", _WORK / "chroma_db")

# Must be set before any application module is imported.
os.environ.update(
    CONSUMERGUARD_DB_PATH=str(_WORK / "test.db"),
    CONSUMERGUARD_CHROMA_DIR=str(_WORK / "chroma_db"),
    CONSUMERGUARD_RAW_DIR=str(_WORK / "raw"),
    CONSUMERGUARD_UPLOADS_PATH=str(_WORK / "uploaded_documents.json"),
    JWT_SECRET_KEY="test-only-secret",
    GEMINI_API_KEY="test-key-not-real",
)
os.environ.pop("ADMIN_SETUP_KEY", None)

import pytest
from fastapi.testclient import TestClient

import app.llm
from backend import crud, database
from backend.main import app as api_app

FAKE_ANSWER = """## Complaint Category
Defective Product. The item stopped working.

## Summary of Your Situation
You bought a product that failed.

## Applicable Consumer Rights
- Redressal may be available [Source 1]

## Relevant Legal Provisions
- See [Source 1]

## Possible Violations
There may be a deficiency, if proven.

## Recommended Actions
1. Write to the seller.

## Evidence Checklist
- Invoice

## Where to File a Complaint
National Consumer Helpline 1915.

## Complaint Draft
To [Seller name]

## Important Disclaimer
---
*This information is provided for general guidance only and does not constitute legal advice.*
---"""


class FakeGemini:
    """Records prompts; raises `error` when one is set."""

    def __init__(self):
        self.prompts: list[str] = []
        self.error: Exception | None = None
        self.hook = None
        self.answer = FAKE_ANSWER

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.hook:
            self.hook()
        if self.error:
            raise self.error
        return self.answer


@pytest.fixture(autouse=True)
def gemini(monkeypatch):
    fake = FakeGemini()
    monkeypatch.setattr(app.llm, "generate", fake)
    return fake


@pytest.fixture(autouse=True)
def fresh_database():
    database.Base.metadata.drop_all(bind=database.engine)
    database.init_db()
    yield


@pytest.fixture
def client():
    return TestClient(api_app, raise_server_exceptions=False)


@pytest.fixture
def db():
    session = database.SessionLocal()
    yield session
    session.close()


@pytest.fixture
def make_user(client, db):
    """Create an account and return (auth headers, response body)."""

    def _make(email="asha@example.com", name="Asha", password="secret123", admin=False):
        if admin:
            crud.create_user(db, email, name, password, is_admin=True)
            response = client.post("/api/auth/login", json={"email": email, "password": password})
        else:
            response = client.post(
                "/api/auth/register",
                json={"email": email, "username": name, "password": password},
            )
        assert response.status_code in (200, 201), response.text
        body = response.json()
        return {"Authorization": f"Bearer {body['access_token']}"}, body

    return _make


@pytest.fixture(scope="session")
def work_dir():
    return _WORK


def pytest_sessionfinish(session, exitstatus):
    database.engine.dispose()
    shutil.rmtree(_WORK, ignore_errors=True)
