import pytest
from fastapi import APIRouter
from pydantic import ValidationError
from sqlalchemy import text

from app.core.config import Settings
from tests.conftest import API

URL = "postgresql+psycopg://user@localhost/db"


def test_health_and_docs(client):
    body = client.get(f"{API}/health").json()
    assert body["success"] is True and body["data"]["status"] == "ok"
    assert body["meta"]["request_id"]
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert f"{API}/papers/{{paper_id}}" in paths


def test_database_connectivity(client, db):
    assert db.scalar(text("SELECT 1")) == 1
    assert client.get(f"{API}/health/db").json()["data"]["database"] == "reachable"


def test_cors_allows_only_listed_origins(client):
    headers = {"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}
    allowed = client.options(f"{API}/users", headers=headers)
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    denied = client.options(f"{API}/users", headers={**headers, "Origin": "http://evil.test"})
    assert "access-control-allow-origin" not in denied.headers


@pytest.mark.parametrize("overrides", [
    {"database_url": "sqlite:///x.db"},
    {"cors_origins": "*"},
    {"environment": "production", "enable_demo_endpoints": True},
])
def test_unsafe_settings_are_rejected(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{"database_url": URL, "environment": "test", **overrides})


def test_demo_endpoint_can_be_disabled():
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings = Settings(_env_file=None, database_url=URL, enable_demo_endpoints=False)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"{API}/demo/publish", json={}).status_code == 404


def test_auth_module_can_guard_every_entity_route(app, client):
    from fastapi import HTTPException

    from app.api.deps import access_guard

    def deny():
        raise HTTPException(401, "Login required")

    app.dependency_overrides[access_guard] = deny
    response = client.get(f"{API}/users")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert client.get(f"{API}/health").status_code == 200
