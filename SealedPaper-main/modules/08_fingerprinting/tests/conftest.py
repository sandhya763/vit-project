import os
from pathlib import Path

import pytest
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from examples.make_sample_original import build
from sealedpaper_fingerprinting import deps
from sealedpaper_fingerprinting.config import Settings
from sealedpaper_fingerprinting.models import Base
from sealedpaper_fingerprinting.router import router
from sealedpaper_fingerprinting.service import FingerprintService

SECRET = b"test-only-secret-0123456789-abcdefghij"


@pytest.fixture(scope="session")
def original() -> bytes:
    return build(3)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(secret=SECRET, storage_dir=tmp_path / "store")


@pytest.fixture
def db_engine():
    """SQLite by default; set TEST_DATABASE_URL to run against a DISPOSABLE PostgreSQL database."""
    url = os.environ.get("TEST_DATABASE_URL")
    engine = create_engine(url) if url else create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db(db_engine):
    with Session(db_engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def service(db, settings):
    return FingerprintService(db, settings)


def target(centre="C-1", **kw):
    return {"paper_id": "P-1", "exam_id": "E-1", "centre_id": centre, **kw}


@pytest.fixture
def two_copies(service, original):
    return {c: service.distribute(original, actor="admin", **target(c)) for c in ("C-1", "C-2")}


@pytest.fixture
def client(db_engine, settings):
    def get_db():
        with Session(db_engine, expire_on_commit=False) as session:
            yield session

    def get_user(x_role: str = Header("none")):
        return deps.Principal(f"user-{x_role}", frozenset({x_role}))

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides.update({
        deps.get_db: get_db, deps.get_current_user: get_user, deps.get_settings: lambda: settings,
        deps.get_assignment_authorizer: lambda: (lambda user, t: t.centre_id != "C-BLOCKED")})
    return TestClient(app)
