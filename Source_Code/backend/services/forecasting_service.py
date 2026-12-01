"""Booked-volume forecasts per clinic, stored in the `forecasts` table (ML prediction)."""
from __future__ import annotations

import pandas as pd

from backend.security import check_clinic, clinic_scope, require
from backend.services import audit
from backend.services.errors import ValidationFailed
from datetime import datetime

from database.db import now_str, rows, transaction
from forecasting.methods import DEFAULT_METHOD, METHODS, forecast, holdout_test


def booked_history(conn, clinic_id: int, before_day: str) -> pd.Series:
    """Daily count of booked (non-cancelled) appointments on business days before `before_day`."""
    data = rows(conn, """SELECT date(s.start_time) AS day, COUNT(a.appointment_id) AS n
                         FROM slots s LEFT JOIN appointments a ON a.slot_id = s.slot_id AND a.status <> 'cancelled'
                         WHERE s.clinic_id = ? AND date(s.start_time) < ? GROUP BY day ORDER BY day""",
                (clinic_id, before_day))
    if not data:
        return pd.Series(dtype=float)
    s = pd.Series({pd.Timestamp(d["day"]): d["n"] for d in data}, dtype=float)
    return s[s.index.dayofweek < 5]


def run_forecasts(conn, user: dict | None, horizon: int = 10, method: str = DEFAULT_METHOD,
                  today: str | None = None) -> dict:
    if user is not None:
        require(user, "run_models")
    if method not in METHODS:
        raise ValidationFailed(f"method must be one of {sorted(METHODS)}")
    if not 1 <= horizon <= 30:
        raise ValidationFailed("horizon must be 1-30 business days")
    today = today or now_str()[:10]
    stamp = datetime.now().isoformat(sep=" ", timespec="microseconds")   # unique per run
    out = []
    with transaction(conn):
        for c in rows(conn, "SELECT clinic_id FROM clinics"):
            hist = booked_history(conn, c["clinic_id"], today)
            if len(hist) < 5:
                continue
            fc = forecast(hist, horizon, method)
            for d, v in fc.items():
                conn.execute("INSERT INTO forecasts (clinic_id, forecast_date, predicted, method, created_at) VALUES (?,?,?,?,?)",
                             (c["clinic_id"], d.strftime("%Y-%m-%d"), float(v), method, stamp))
                out.append({"clinic_id": c["clinic_id"], "date": d.strftime("%Y-%m-%d"), "predicted": round(float(v), 1)})
        audit.log(conn, user["user_id"] if user else None, "forecast", "forecasts", None, {"method": method, "rows": len(out)})
    return {"kind": "ml_prediction", "method": method, "created_at": stamp, "rows": len(out)}


def latest_forecast(conn, user: dict, clinic_id: int | None = None) -> dict:
    require(user, "view_forecast")
    sql = """SELECT f.clinic_id, cl.name AS clinic, f.forecast_date, ROUND(f.predicted, 1) AS predicted, f.method, f.created_at
             FROM forecasts f JOIN clinics cl USING (clinic_id)
             WHERE f.created_at = (SELECT MAX(created_at) FROM forecasts)"""
    params: list = []
    if clinic_id is not None:
        check_clinic(user, clinic_id)
        sql += " AND f.clinic_id = ?"; params.append(clinic_id)
    scope = clinic_scope(user)
    if scope is not None:
        sql += f" AND f.clinic_id IN ({','.join('?' * len(scope)) or 'NULL'})"; params += sorted(scope)
    return {"kind": "ml_prediction", "note": "Forecast of BOOKED appointments (limited by available slots), not total demand.",
            "items": rows(conn, sql + " ORDER BY f.forecast_date, f.clinic_id", tuple(params))}


def accuracy_check(conn, user: dict, test_days: int = 10, today: str | None = None) -> dict:
    """Hold back the last `test_days` business days per clinic and score each method on them."""
    require(user, "view_forecast")
    today = today or now_str()[:10]
    result = []
    for c in rows(conn, "SELECT clinic_id, name FROM clinics"):
        hist = booked_history(conn, c["clinic_id"], today)
        if len(hist) < test_days + 10:
            continue
        for m in METHODS:
            e = holdout_test(hist, test_days, m)
            result.append({"clinic": c["name"], "method": m, **{k: round(v, 3) if isinstance(v, float) else v for k, v in e.items()}})
    return {"kind": "ml_prediction", "test_days": test_days, "items": result}
