"""FastAPI backend for the multi-clinic scheduling prototype.

Run from the Source_Code folder:
    uvicorn backend.main:app --reload
Then open http://127.0.0.1:8000 (booking page) or http://127.0.0.1:8000/docs (API explorer).

Every response says what kind of output it is:
  booking_operation          - a real change or read of the booking record
  ml_prediction              - a model output (risk score or forecast)
  management_recommendation  - a suggested staffing or contact action for staff to review
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterator

from fastapi import Depends, FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

import config
from backend import schemas
from backend.security import create_token, require, verify_password, verify_token
from backend.services import audit, booking, forecasting_service, patient_import, patients, predictions, reports, staffing
from backend.services.errors import ServiceError, Unauthorized, ValidationFailed
from database import db

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="Multi-Clinic Scheduling Support API",
              description="CAP 490 prototype. Synthetic data only. Predictions are advisory; staff decide.",
              version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(ServiceError)
async def service_error_handler(_: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})


def get_conn() -> Iterator[sqlite3.Connection]:
    if not Path(config.DB_PATH).exists():
        raise ServiceError("database not found; run:  python -m database.init_db")
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


def current_user(authorization: str = Header(default="")) -> dict:
    if not authorization.lower().startswith("bearer "):
        raise Unauthorized("sign in first (missing bearer token)")
    return verify_token(authorization.split(" ", 1)[1].strip())


# ---------------------------------------------------------------- pages and health
@app.get("/", include_in_schema=False)
def booking_page():
    return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/health")
def health(conn=Depends(get_conn)):
    n = db.one(conn, "SELECT COUNT(*) AS n FROM appointments")["n"]
    return {"status": "ok", "appointments": n, "model": str(Path(config.MODEL_PATH).name)}


# ---------------------------------------------------------------- authentication
@app.post("/auth/login")
def login(body: schemas.LoginRequest, conn=Depends(get_conn)):
    u = db.one(conn, "SELECT * FROM users WHERE username = ? AND is_active = 1", (body.username,))
    if not u or not verify_password(body.password, u["password_hash"]):
        audit.log(conn, None, "login_failed", "user", body.username)
        raise Unauthorized("wrong username or password")
    u["clinic_ids"] = [r["clinic_id"] for r in db.rows(conn, "SELECT clinic_id FROM user_clinics WHERE user_id = ?", (u["user_id"],))]
    audit.log(conn, u["user_id"], "login", "user", u["user_id"])
    return {"access_token": create_token(u), "token_type": "bearer",
            "today": config.today().isoformat(), "timezone": config.TIMEZONE,   # clinic clock, shared by all pages
            "user": {"username": u["username"], "full_name": u["full_name"], "role": u["role"], "clinic_ids": u["clinic_ids"]}}


@app.get("/auth/me")
def me(user=Depends(current_user)):
    return {**user, "clinic_ids": sorted(user["clinic_ids"])}


# ---------------------------------------------------------------- booking operations
@app.get("/clinics")
def clinics(conn=Depends(get_conn), user=Depends(current_user)):
    return booking.list_clinics(conn)


@app.get("/clinicians")
def clinicians(clinic_id: int | None = None, conn=Depends(get_conn), user=Depends(current_user)):
    return booking.list_clinicians(conn, clinic_id)


@app.get("/availability")
def availability(day: str, clinic_id: int | None = None, clinician_id: int | None = None, specialty: str | None = None,
                 conn=Depends(get_conn), user=Depends(current_user)):
    return {"kind": "booking_operation", "items": booking.availability(conn, user, day, clinic_id, clinician_id, specialty)}


@app.get("/availability/summary")
def availability_summary(start_day: str, days: int = 7, conn=Depends(get_conn), user=Depends(current_user)):
    return {"kind": "booking_operation", "items": booking.availability_summary(conn, user, start_day, days)}


@app.get("/patients")
def search_patients(q: str, conn=Depends(get_conn), user=Depends(current_user)):
    return patients.search_patients(conn, user, q)


@app.post("/patients", status_code=201)
def create_patient(body: schemas.PatientCreate, conn=Depends(get_conn), user=Depends(current_user)):
    data = body.model_dump()
    force = data.pop("confirm_new_person")
    return patients.create_patient(conn, user, data, allow_possible_duplicate=force)


async def uploaded_file(request: Request) -> bytes:
    """Read the raw request body, stopping as soon as it passes the size limit."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > patient_import.MAX_BYTES:
            raise ValidationFailed("the file is larger than 2 MB")
    return bytes(data)


@app.get("/patients/import-template")
def patient_import_template(user=Depends(current_user)):
    require(user, "create_patient")
    return Response(patient_import.template(), media_type=patient_import.XLSX_TYPE,
                    headers={"Content-Disposition": 'attachment; filename="patient_upload_template.xlsx"'})


@app.post("/patients/import")
def import_patients(check_only: bool = True, user=Depends(current_user), conn=Depends(get_conn),
                    content: bytes = Depends(uploaded_file)):
    """Body = the .xlsx file itself. check_only=true previews the result without saving anything."""
    return patient_import.import_patients(conn, user, content, check_only)


@app.get("/appointments")
def list_appointments(day: str, clinic_id: int | None = None, status: str | None = None,
                      conn=Depends(get_conn), user=Depends(current_user)):
    return {"kind": "booking_operation", "items": booking.list_appointments(conn, user, day, clinic_id, status)}


@app.post("/appointments", status_code=201)
def create_appointment(body: schemas.BookingRequest, conn=Depends(get_conn), user=Depends(current_user)):
    result = booking.create_appointment(conn, user, body.slot_id, body.patient_id)
    # Instant risk score, as a separate step: if it fails, the booking still stands.
    try:
        predictions.score_appointments(conn, user, [result["appointment"]["appointment_id"]])
        result["prediction_status"] = "scored"
    except Exception as exc:                       # noqa: BLE001 - prediction must never block booking
        result["prediction_status"] = f"not scored ({type(exc).__name__}); booking unaffected"
    return result


@app.post("/appointments/{appointment_id}/cancel")
def cancel(appointment_id: int, body: schemas.CancelRequest, conn=Depends(get_conn), user=Depends(current_user)):
    return booking.cancel_appointment(conn, user, appointment_id, body.reason)


@app.post("/appointments/{appointment_id}/confirm")
def confirm(appointment_id: int, conn=Depends(get_conn), user=Depends(current_user)):
    return booking.confirm_appointment(conn, user, appointment_id)


@app.post("/appointments/{appointment_id}/outcome")
def outcome(appointment_id: int, body: schemas.OutcomeRequest, conn=Depends(get_conn), user=Depends(current_user)):
    return booking.record_outcome(conn, user, appointment_id, body.outcome)


# ---------------------------------------------------------------- ML predictions
@app.get("/predictions/contact-list")
def contact_list(day: str, clinic_id: int | None = None, share: float | None = None,
                 conn=Depends(get_conn), user=Depends(current_user)):
    return predictions.contact_list(conn, user, day, clinic_id, share)


@app.post("/predictions/score-upcoming")
def score_upcoming(days: int = 14, conn=Depends(get_conn), user=Depends(current_user)):
    return predictions.score_upcoming(conn, user, days)


@app.get("/forecast")
def forecast(clinic_id: int | None = None, conn=Depends(get_conn), user=Depends(current_user)):
    return forecasting_service.latest_forecast(conn, user, clinic_id)


@app.post("/forecast/run")
def run_forecast(horizon: int = 10, method: str = "weekday_average", conn=Depends(get_conn), user=Depends(current_user)):
    return forecasting_service.run_forecasts(conn, user, horizon, method)


@app.get("/forecast/accuracy")
def forecast_accuracy(test_days: int = 10, conn=Depends(get_conn), user=Depends(current_user)):
    return forecasting_service.accuracy_check(conn, user, test_days)


@app.get("/model/card")
def model_card(user=Depends(current_user)):
    require(user, "view_model")
    path = Path(__file__).resolve().parent.parent / "machine_learning" / "reports" / "model_card.md"
    return {"kind": "report", "markdown": path.read_text(encoding="utf-8") if path.exists() else "Run python -m machine_learning.train_public"}


# ---------------------------------------------------------------- recommendations and reports
@app.post("/staff-plan")
def staff_plan(body: schemas.PlanRequest, conn=Depends(get_conn), user=Depends(current_user)):
    data = body.model_dump()
    start, days = data.pop("start_day"), data.pop("days")
    return staffing.staff_plan(conn, user, start, days, staffing.PlanAssumptions(**data))


@app.get("/reports/clinic-summary")
def clinic_summary(start_day: str, end_day: str, conn=Depends(get_conn), user=Depends(current_user)):
    return reports.clinic_summary(conn, user, start_day, end_day)


@app.get("/reports/model-monitoring")
def model_monitoring(start_day: str, end_day: str, conn=Depends(get_conn), user=Depends(current_user)):
    return reports.model_monitoring(conn, user, start_day, end_day)


@app.get("/audit")
def audit_log(limit: int = 200, conn=Depends(get_conn), user=Depends(current_user)):
    require(user, "view_audit")
    return audit.recent(conn, min(limit, 1000))
