from uuid import uuid4

import pytest

from tests.conftest import API

RESOURCES = [
    ("roles", "role", "role_id"),
    ("users", "user", "user_id"),
    ("centres", "centre", "centre_id"),
    ("exams", "exam", "exam_id"),
    ("question-banks", "bank", "question_bank_id"),
    ("questions", "question", "question_id"),
    ("papers", "paper", "paper_id"),
    ("distributions", "distribution", "distribution_id"),
    ("security-events", "event", "event_id"),
]


@pytest.mark.parametrize("resource,key,id_name", RESOURCES)
def test_get_and_list(client, world, resource, key, id_name):
    record_id = world[key][id_name]
    one = client.get(f"{API}/{resource}/{record_id}")
    assert one.status_code == 200 and one.json()["data"][id_name] == record_id
    page = client.get(f"{API}/{resource}?limit=10").json()
    assert page["meta"]["total"] == 1 and page["data"][0][id_name] == record_id


@pytest.mark.parametrize("resource,key,id_name,change", [
    ("roles", "role", "role_id", {"description": "Exam controller"}),
    ("users", "user", "user_id", {"centre_id": None}),
    ("centres", "centre", "centre_id", {"status": "suspended"}),
    ("exams", "exam", "exam_id", {"status": "scheduled"}),
    ("question-banks", "bank", "question_bank_id", {"subject": "IT"}),
    ("questions", "question", "question_id", {"metadata": {"unit": 2}}),
    ("papers", "paper", "paper_id", {"status": "sealed", "content_hash": "ab" * 32}),
    ("distributions", "distribution", "distribution_id", {"status": "in_transit"}),
    ("security-events", "event", "event_id", {"status": "resolved"}),
])
def test_update(client, world, resource, key, id_name, change):
    response = client.patch(f"{API}/{resource}/{world[key][id_name]}", json=change)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert {k: data[k] for k in change} == change
    assert data["updated_at"] > world[key]["updated_at"]


def test_delete(client, make):
    centre = make("centres", code="DEL", name="Temp", city="Chennai")
    url = f"{API}/centres/{centre['centre_id']}"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("resource,key,id_name", [
    ("roles", "role", "role_id"),
    ("centres", "centre", "centre_id"),
    ("exams", "exam", "exam_id"),
    ("question-banks", "bank", "question_bank_id"),
    ("questions", "question", "question_id"),
])
def test_referenced_records_cannot_be_deleted(client, world, resource, key, id_name):
    url = f"{API}/{resource}/{world[key][id_name]}"
    response = client.delete(url)
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "REFERENCE_CONFLICT"
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("resource", ["papers", "distributions", "security-events", "audit-logs"])
def test_custody_records_have_no_delete(client, resource):
    assert client.delete(f"{API}/{resource}/{uuid4()}").status_code == 405


def test_paper_ids_and_question_order(make, world):
    second = make("questions", question_bank_id=world["bank"]["question_bank_id"], content="Q2")
    ids = [second["question_id"], world["question"]["question_id"]]
    paper = make("papers", exam_id=world["exam"]["exam_id"], variant_code="B",
                 generation_id=world["paper"]["generation_id"], question_ids=ids)
    assert paper["question_ids"] == ids
    assert paper["generation_id"] == world["paper"]["generation_id"]


def test_filters(client, world):
    exam_id = world["exam"]["exam_id"]
    assert client.get(f"{API}/papers?exam_id={exam_id}").json()["meta"]["total"] == 1
    assert client.get(f"{API}/papers?exam_id={uuid4()}").json()["meta"]["total"] == 0
    assert client.get(f"{API}/security-events?severity=low").json()["meta"]["total"] == 0
