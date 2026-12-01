"""Basic reports for clinic administrators, plus live model monitoring."""
from __future__ import annotations

from backend.security import clinic_scope, require
from backend.services.errors import ValidationFailed
from database.db import rows


def clinic_summary(conn, user: dict, start_day: str, end_day: str) -> dict:
    require(user, "view_reports")
    if not (len(start_day) == 10 and len(end_day) == 10 and start_day <= end_day):
        raise ValidationFailed("give start_day <= end_day as YYYY-MM-DD")
    scope = clinic_scope(user)
    extra = "" if scope is None else f" AND cl.clinic_id IN ({','.join('?' * len(scope)) or 'NULL'})"
    params = (start_day, end_day, *([] if scope is None else sorted(scope)))
    data = rows(conn, f"""
        SELECT cl.name AS clinic, COUNT(s.slot_id) AS slots,
               SUM(a.status IS NOT NULL AND a.status <> 'cancelled') AS booked,
               SUM(a.status = 'attended') AS attended, SUM(a.status = 'no_show') AS no_shows,
               (SELECT COUNT(*) FROM appointments x JOIN slots y USING (slot_id)
                 WHERE x.clinic_id = cl.clinic_id AND x.status = 'cancelled' AND date(y.start_time) BETWEEN ? AND ?) AS cancelled
        FROM clinics cl JOIN slots s ON s.clinic_id = cl.clinic_id
        LEFT JOIN appointments a ON a.slot_id = s.slot_id AND a.status <> 'cancelled'
        WHERE date(s.start_time) BETWEEN ? AND ? {extra}
        GROUP BY cl.clinic_id ORDER BY cl.clinic_id""", (start_day, end_day) + params)
    for d in data:
        finished = (d["attended"] or 0) + (d["no_shows"] or 0)
        d["no_show_rate"] = round(d["no_shows"] / finished, 3) if finished else None
        d["slot_use"] = round(d["booked"] / d["slots"], 3) if d["slots"] else None
        d["attended_share_of_slots"] = round(d["attended"] / d["slots"], 3) if d["slots"] else None
    return {"kind": "report", "start_day": start_day, "end_day": end_day, "items": data}


def model_monitoring(conn, user: dict, start_day: str, end_day: str) -> dict:
    """Compare the risk predicted before each visit with what happened (calibration by band)."""
    require(user, "view_model")
    data = rows(conn, """
        SELECT pr.risk_band AS band, COUNT(*) AS n, AVG(pr.risk) AS mean_predicted,
               AVG(CASE WHEN a.status = 'no_show' THEN 1.0 ELSE 0.0 END) AS actual_rate
        FROM appointments a JOIN slots s USING (slot_id)
        JOIN predictions pr ON pr.prediction_id = (SELECT MAX(prediction_id) FROM predictions p2
                                                   WHERE p2.appointment_id = a.appointment_id AND p2.scored_at <= s.start_time)
        WHERE a.status IN ('attended','no_show') AND date(s.start_time) BETWEEN ? AND ?
        GROUP BY pr.risk_band ORDER BY mean_predicted""", (start_day, end_day))
    total = sum(d["n"] for d in data)
    return {"kind": "report", "items": data, "n": total,
            "note": "If actual rates drift away from predicted ones, recalibrate or retrain (monthly check)."}
