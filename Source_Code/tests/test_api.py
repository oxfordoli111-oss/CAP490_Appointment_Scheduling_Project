"""End-to-end API tests. They need FastAPI and httpx (pip install -r requirements.txt).
They are skipped automatically where those packages are missing."""
from datetime import date

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

PASSWORD = "api-test-password"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    import config
    from database import init_db
    path = tmp_path_factory.mktemp("api") / "api.db"
    init_db.build(path, today=date.today(), password=PASSWORD, quiet=True, n_patients=400, weeks_back=6, weeks_ahead=2)
    config.DB_PATH = path
    from backend.main import app
    return TestClient(app)


def login(client, username):
    r = client.post("/auth/login", json={"username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_health_and_pages(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Multi-Clinic Booking" in client.get("/").text


def test_login_required_and_wrong_password(client):
    assert client.get("/clinics").status_code == 401
    assert client.post("/auth/login", json={"username": "admin", "password": "nope"}).status_code == 401


def test_book_and_cancel_flow(client):
    h = login(client, "north.reception")
    day = None
    for offset in range(1, 10):
        d = date.fromordinal(date.today().toordinal() + offset)
        if d.weekday() < 5:
            items = client.get("/availability", params={"day": d.isoformat(), "clinic_id": 1}, headers=h).json()["items"]
            if items:
                day, slot = d, items[0]
                break
    assert day, "no free slot found"
    p = client.get("/patients", params={"q": "SYN0003"}, headers=h).json()[0]
    r = client.post("/appointments", json={"slot_id": slot["slot_id"], "patient_id": p["patient_id"]}, headers=h)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["kind"] == "booking_operation" and body["prediction_status"] == "scored"
    again = client.post("/appointments", json={"slot_id": slot["slot_id"], "patient_id": p["patient_id"] + 1}, headers=h)
    assert again.status_code == 409
    cid = body["appointment"]["appointment_id"]
    assert client.post(f"/appointments/{cid}/cancel", json={"reason": "test"}, headers=h).json()["appointment"]["status"] == "cancelled"


def test_role_limits(client):
    h = login(client, "dr.sharma")
    assert client.post("/staff-plan", json={"start_day": date.today().isoformat()}, headers=h).status_code == 403
    assert client.get("/audit", headers=login(client, "network.manager")).status_code == 403
    assert client.get("/audit", headers=login(client, "admin")).status_code == 200


def test_prediction_and_recommendation_labels(client):
    h = login(client, "network.manager")
    d = date.fromordinal(date.today().toordinal() + 1).isoformat()
    assert client.get("/predictions/contact-list", params={"day": d}, headers=h).json()["kind"] == "ml_prediction"
    assert client.get("/forecast", headers=h).json()["kind"] == "ml_prediction"
    plan = client.post("/staff-plan", json={"start_day": d, "days": 3}, headers=h).json()
    assert plan["kind"] == "management_recommendation"


def test_validation_errors(client):
    h = login(client, "north.reception")
    assert client.get("/availability", params={"day": "June 3"}, headers=h).status_code == 422
    assert client.post("/appointments", json={"slot_id": -1, "patient_id": 1}, headers=h).status_code == 422


def test_patient_excel_upload(client):
    import io
    from openpyxl import load_workbook
    assert client.get("/patients/import-template").status_code == 401
    assert client.post("/patients/import", content=b"x").status_code == 401
    h = login(client, "north.reception")
    wb = load_workbook(io.BytesIO(client.get("/patients/import-template", headers=h).content))
    for i, v in enumerate(["Mina", "Uploadson", "2001-02-03", "F"], start=1):
        wb["Patients"].cell(2, i, v)
    out = io.BytesIO()
    wb.save(out)
    assert client.post("/patients/import", content=out.getvalue(), headers=h).json()["check_only"] is True
    assert client.get("/patients", params={"q": "Uploadson"}, headers=h).json() == []
    r = client.post("/patients/import", params={"check_only": False}, content=out.getvalue(), headers=h)
    assert r.status_code == 200 and r.json()["accepted"] == 1
    assert len(client.get("/patients", params={"q": "Uploadson"}, headers=h).json()) == 1
    assert client.post("/patients/import", content=b"x" * (2 * 1024 * 1024 + 1), headers=h).status_code == 422
