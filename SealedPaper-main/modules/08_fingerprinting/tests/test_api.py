import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sealedpaper_fingerprinting.router import router

ADMIN, INV = {"x-role": "admin"}, {"x-role": "investigator"}
TARGET = {"paper_id": "P-1", "exam_id": "E-1", "centre_id": "C-1"}


def pdf(data):
    return {"file": ("paper.pdf", data, "application/pdf")}


def test_full_flow(client, original):
    created = client.post("/fingerprinting/fingerprints", json=TARGET, headers=ADMIN)
    assert created.status_code == 201
    fid = created.json()["fingerprint_id"]
    assert client.post("/fingerprinting/fingerprints", json=TARGET, headers=ADMIN).status_code == 409

    applied = client.post(f"/fingerprinting/fingerprints/{fid}/apply", files=pdf(original), headers=ADMIN)
    assert applied.status_code == 200 and applied.headers["x-fingerprint-id"] == fid
    assert client.post(f"/fingerprinting/fingerprints/{fid}/apply", files=pdf(original),
                       headers=ADMIN).status_code == 409
    assert client.get(f"/fingerprinting/fingerprints/{fid}/copy", headers=ADMIN).content == applied.content

    other = client.post("/fingerprinting/distribute", files=pdf(original),
                        data={**TARGET, "centre_id": "C-2"}, headers=ADMIN)
    assert other.status_code == 200 and other.content != applied.content

    for url, n in (("/fingerprinting/examinations/E-1/fingerprints", 2),
                   ("/fingerprinting/centres/C-2/fingerprints", 1)):
        assert len(client.get(url, headers=ADMIN).json()) == n
    assert client.get(f"/fingerprinting/fingerprints/{fid}", headers=INV).json()["centre_id"] == "C-1"

    report = client.post("/fingerprinting/verifications", files=pdf(other.content), headers=INV)
    assert report.status_code == 201 and report.json()["centre_id"] == "C-2"
    again = client.get(f"/fingerprinting/verifications/{report.json()['report_id']}", headers=INV)
    assert again.json()["centre_id"] == "C-2"

    code = created.json()["tracking_code"]
    compared = client.post("/fingerprinting/compare", json={"value": code}, headers=INV).json()
    assert compared["registered"] and compared["centre_id"] == "C-1"
    missing = client.post("/fingerprinting/compare", json={"value": "f" * 16}, headers=INV).json()
    assert not missing["registered"] and missing["centre_id"] is None


@pytest.mark.parametrize("method,url,role", [
    ("post", "/fingerprinting/fingerprints", "investigator"),
    ("post", "/fingerprinting/fingerprints/x/apply", "investigator"),
    ("post", "/fingerprinting/distribute", "investigator"),
    ("get", "/fingerprinting/fingerprints/x", "centre"),
    ("get", "/fingerprinting/fingerprints/x/copy", "investigator"),
    ("get", "/fingerprinting/examinations/E-1/fingerprints", "centre"),
    ("get", "/fingerprinting/centres/C-1/fingerprints", "centre"),
    ("post", "/fingerprinting/verifications", "admin"),
    ("get", "/fingerprinting/verifications/x", "admin"),
    ("post", "/fingerprinting/compare", "admin"),
])
def test_permissions(client, method, url, role):
    assert getattr(client, method)(url, headers={"x-role": role}).status_code == 403


def test_unauthorised_centre_and_bad_input(client, original):
    blocked = {**TARGET, "centre_id": "C-BLOCKED"}
    assert client.post("/fingerprinting/fingerprints", json=blocked, headers=ADMIN).status_code == 403
    assert client.post("/fingerprinting/fingerprints", json={**TARGET, "centre_id": "../x"},
                       headers=ADMIN).status_code == 422
    assert client.post("/fingerprinting/verifications", files=pdf(b"nope"), headers=INV).status_code == 422
    assert client.post("/fingerprinting/distribute", files=pdf(original),
                       data={**TARGET, "config": '{"bogus":1}'}, headers=ADMIN).status_code == 422
    assert client.get("/fingerprinting/verifications/none", headers=INV).status_code == 404


def test_upload_size_limit(client, settings):
    big = b"%PDF-" + b"0" * settings.max_upload_bytes
    assert client.post("/fingerprinting/verifications", files=pdf(big), headers=INV).status_code == 413


def test_unwired_module_fails_closed():
    app = FastAPI()
    app.include_router(router)
    assert TestClient(app).get("/fingerprinting/fingerprints/x").status_code == 503
