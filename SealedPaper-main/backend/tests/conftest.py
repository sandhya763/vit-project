"""Tests run against a dedicated PostgreSQL database, migrated with Alembic."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import make_url, text

ROOT = Path(__file__).resolve().parents[1]
URL = os.environ.get("TEST_DATABASE_URL") or dotenv_values(ROOT / ".env").get("TEST_DATABASE_URL")
if not URL:
    pytest.exit("Set TEST_DATABASE_URL (see README, Testing)", returncode=2)
if "test" not in (make_url(URL).database or ""):
    pytest.exit("The test database name must contain 'test': tests erase all data", returncode=2)

os.environ.update(
    DATABASE_URL=URL,
    ENVIRONMENT="test",
    ENABLE_DEMO_ENDPOINTS="true",
    ENABLE_DOCS="true",
    API_PREFIX="/api/v1",
    CORS_ORIGINS="http://localhost:5173",
    LOG_LEVEL="WARNING",
    WS_QUEUE_SIZE="100",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import get_engine, get_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402

API = "/api/v1"


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables(migrated_database):
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with get_engine().begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} CASCADE"))
    yield


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    with get_session_factory()() as session:
        yield session


@pytest.fixture
def make(client):
    """POST a record and return its data."""

    def _make(resource: str, **body):
        response = client.post(f"{API}/{resource}", json=body)
        assert response.status_code == 201, response.text
        return response.json()["data"]

    return _make


@pytest.fixture
def world(make):
    """One connected record of each core entity."""
    role = make("roles", name="controller")
    centre = make("centres", code="CHN-001", name="Centre One", city="Chennai", capacity=200)
    user = make("users", username="asha", email="asha@example.com", full_name="Asha K",
                role_id=role["role_id"], centre_id=centre["centre_id"])
    exam = make("exams", code="CS101", title="Data Structures", subject="CS",
                duration_minutes=180, scheduled_at="2027-01-10T09:00:00+05:30")
    bank = make("question-banks", name="DS bank", subject="CS", exam_id=exam["exam_id"])
    question = make("questions", question_bank_id=bank["question_bank_id"],
                    content="Define a stack.", marks=2, metadata={"unit": 1})
    paper = make("papers", exam_id=exam["exam_id"], variant_code="A",
                 question_ids=[question["question_id"]])
    distribution = make("distributions", paper_id=paper["paper_id"], centre_id=centre["centre_id"])
    event = make("security-events", event_type="access.denied", severity="high",
                 source="tests", description="Sample event", paper_id=paper["paper_id"])
    return {
        "role": role, "centre": centre, "user": user, "exam": exam, "bank": bank,
        "question": question, "paper": paper, "distribution": distribution, "event": event,
    }
