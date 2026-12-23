import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.conftest import API


def test_changes_are_audited(client, make):
    centre = make("centres", code="AUD", name="A", city="Chennai")
    url = f"{API}/centres/{centre['centre_id']}"
    client.patch(url, json={"status": "inactive"})
    client.patch(url, json={"status": "inactive"})  # no change, no entry
    client.delete(url)
    logs = client.get(f"{API}/audit-logs?entity_id={centre['centre_id']}").json()["data"]
    assert sorted(x["action"] for x in logs) == [
        "examination_centre.create", "examination_centre.delete", "examination_centre.update"]
    update = next(x for x in logs if x["action"].endswith("update"))
    assert update["details"]["status"] == {"from": "active", "to": "inactive"}
    assert update["request_id"]


def test_question_text_is_not_copied_into_audit(client, world):
    assert "Define a stack" not in client.get(f"{API}/audit-logs?limit=200").text


@pytest.mark.parametrize("statement", ["DELETE FROM audit_logs", "UPDATE audit_logs SET action='x'"])
def test_audit_log_is_append_only(make, db, statement):
    make("roles", name="r")
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text(statement))
