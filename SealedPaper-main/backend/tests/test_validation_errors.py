from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.entities import CentreUpdate, ExamCreate, UserCreate
from tests.conftest import API


def test_schema_validation():
    with pytest.raises(ValidationError):
        UserCreate(username="a b", email="nope", full_name="x", role_id=uuid4())
    with pytest.raises(ValidationError):  # naive datetime
        ExamCreate(code="X", title="t", subject="s", duration_minutes=10,
                   scheduled_at="2027-01-01T10:00:00")
    with pytest.raises(ValidationError):
        CentreUpdate()
    with pytest.raises(ValidationError):
        CentreUpdate(name=None)
    assert CentreUpdate(address=None).model_dump(exclude_unset=True) == {"address": None}


@pytest.mark.parametrize("body", [
    {"code": "A", "name": "B", "city": "C", "capacity": -1},
    {"code": "A", "name": "B", "city": "C", "unknown": "field"},
    {"code": "has space", "name": "B", "city": "C"},
    {"name": "B"},
])
def test_invalid_body(client, body):
    response = client.post(f"{API}/centres", json=body)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR" and error["details"]


def test_validation_error_does_not_echo_input(client):
    response = client.post(f"{API}/roles", json={"name": "bad name SENSITIVE"})
    assert response.status_code == 422 and "SENSITIVE" not in response.text


@pytest.mark.parametrize("url,status,code", [
    (f"{API}/users/{uuid4()}", 404, "NOT_FOUND"),
    (f"{API}/users/not-a-uuid", 422, "VALIDATION_ERROR"),
    (f"{API}/nothing", 404, "NOT_FOUND"),
    (f"{API}/users?limit=1000", 422, "VALIDATION_ERROR"),
])
def test_error_envelope(client, url, status, code):
    response = client.get(url)
    assert response.status_code == status
    body = response.json()
    assert body["success"] is False and body["error"]["code"] == code
    assert body["meta"]["request_id"] == response.headers["x-request-id"]


def test_duplicates_are_conflicts(client, make):
    role = make("roles", name="admin")
    user = {"username": "ravi", "email": "ravi@example.com", "full_name": "R",
            "role_id": role["role_id"]}
    make("users", **user)
    response = client.post(f"{API}/users", json={**user, "username": "RAVI", "email": "o@example.com"})
    assert response.status_code == 409 and response.json()["error"]["code"] == "CONFLICT"
    assert "INSERT" not in response.text


def test_unknown_references(client, world):
    user = client.post(f"{API}/users", json={
        "username": "new", "email": "new@example.com", "full_name": "N", "role_id": str(uuid4())})
    assert user.status_code == 409
    paper = client.post(f"{API}/papers", json={
        "exam_id": world["exam"]["exam_id"], "variant_code": "Z", "question_ids": [str(uuid4())]})
    assert paper.status_code == 422
    assert paper.json()["error"]["code"] == "INVALID_REFERENCE"


def test_sql_injection_is_treated_as_text(client, make):
    payload = "x'; DROP TABLE users; --"
    make("centres", code="SQL", name=payload, city=payload)
    found = client.get(f"{API}/centres", params={"city": payload}).json()
    assert found["meta"]["total"] == 1
    assert client.get(f"{API}/users").status_code == 200


def test_unexpected_errors_are_hidden(client, monkeypatch):
    from app.services import entities

    def boom(*args, **kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(entities.roles, "list", boom)
    response = client.get(f"{API}/roles")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret" not in response.text


def test_database_outage_returns_503(app, client):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.db.session import get_db

    engine = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/test",
                           connect_args={"connect_timeout": 2})

    def broken():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = broken
    for path in ("/health/db", "/roles"):
        response = client.get(f"{API}{path}")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
