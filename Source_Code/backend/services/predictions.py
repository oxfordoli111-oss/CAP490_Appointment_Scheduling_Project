"""Machine learning PREDICTIONS on bookings, kept apart from booking operations.

* score_appointments: scores future active appointments and stores them in `predictions`.
* contact_list: ranks scored appointments; the suggested action is a MANAGEMENT RECOMMENDATION
  that staff accept or ignore. Nothing here changes an appointment.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

import pandas as pd

import config
from backend.security import IDENTIFIED_ROLES, check_clinic, clinic_scope, require
from backend.services import audit
from backend.services.errors import ValidationFailed
from database.db import TIME_FMT, now_str, rows, transaction
from machine_learning.scorer import get_model

ACTION = {"High": "Phone call to confirm; offer an earlier or more convenient time",
          "Medium": "SMS reminder with reply to confirm or cancel",
          "Low": "Standard reminder only"}


def feature_frame(conn, appointment_ids: list[int], now: str | None = None) -> pd.DataFrame:
    """Build model inputs from the booking database for the given appointments.

    Patient history counts only visits that FINISHED before both 'now' and this appointment,
    so no future information leaks into the score."""
    if not appointment_ids:
        return pd.DataFrame()
    now = now or now_str()
    marks = ",".join("?" * len(appointment_ids))
    df = pd.DataFrame(rows(conn, f"""
        SELECT a.appointment_id, a.clinic_id, a.booked_at, s.start_time, p.patient_id, p.birth_date, p.gender,
               p.hypertension, p.diabetes, p.alcoholism, p.handicap,
               (SELECT COUNT(*) FROM appointments a2 JOIN slots s2 USING (slot_id)
                 WHERE a2.patient_id = a.patient_id AND a2.status IN ('attended','no_show')
                   AND s2.start_time < MIN(s.start_time, ?)) AS prior_visits,
               (SELECT COUNT(*) FROM appointments a2 JOIN slots s2 USING (slot_id)
                 WHERE a2.patient_id = a.patient_id AND a2.status = 'no_show'
                   AND s2.start_time < MIN(s.start_time, ?)) AS prior_noshows
        FROM appointments a JOIN slots s USING (slot_id) JOIN patients p USING (patient_id)
        WHERE a.appointment_id IN ({marks})""", (now, now, *appointment_ids)))
    start = pd.to_datetime(df.start_time)
    birth = pd.to_datetime(df.birth_date)
    df["age"] = ((start - birth).dt.days // 365.25).clip(lower=0)
    df["lead_days"] = (start.dt.normalize() - pd.to_datetime(df.booked_at).dt.normalize()).dt.days.clip(lower=0)
    df["weekday"] = start.dt.day_name()
    return df.set_index("appointment_id")


def score_appointments(conn, user: dict | None, appointment_ids: list[int], now: str | None = None) -> int:
    """Score and store. `user` is None when called by the scheduled job."""
    frame = feature_frame(conn, appointment_ids, now)
    if frame.empty:
        return 0
    model = get_model(str(config.MODEL_PATH))
    scored = model.score(frame)
    stamp = now or now_str()
    with transaction(conn):
        conn.executemany("""INSERT INTO predictions (appointment_id, model_version, risk, risk_band, reasons, scored_at)
                            VALUES (?,?,?,?,?,?)""",
                         [(int(i), model.version, float(r.risk), r.risk_band, r.reasons, stamp) for i, r in scored.iterrows()])
        audit.log(conn, user["user_id"] if user else None, "score", "predictions", None,
                  {"count": len(scored), "model": model.version})
    return len(scored)


def score_upcoming(conn, user: dict | None, days: int = 14, now: str | None = None) -> dict:
    if user is not None:
        require(user, "run_models")
    if not 1 <= days <= 60:
        raise ValidationFailed("days must be between 1 and 60")
    now = now or now_str()
    until = (datetime.strptime(now, TIME_FMT) + timedelta(days=days)).strftime(TIME_FMT)
    ids = [r["appointment_id"] for r in rows(conn, """
        SELECT a.appointment_id FROM appointments a JOIN slots s USING (slot_id)
        WHERE a.status IN ('booked','confirmed') AND s.start_time > ? AND s.start_time <= ?""", (now, until))]
    n = score_appointments(conn, user, ids, now)
    return {"kind": "ml_prediction", "scored": n, "model_version": get_model(str(config.MODEL_PATH)).version}


def contact_list(conn, user: dict, day: str, clinic_id: int | None = None, share: float | None = None) -> dict:
    """Bookings for one day ranked by predicted risk, with the top `share` marked for contact."""
    require(user, "view_contact_list")
    share = config.CONTACT_SHARE if share is None else share
    if not 0 < share <= 1:
        raise ValidationFailed("share must be between 0 and 1")
    sql = """SELECT a.appointment_id, a.status, a.booked_at, cl.name AS clinic, a.clinic_id, s.start_time, c.full_name AS clinician,
                    p.mrn, p.first_name || ' ' || p.last_name AS patient_name, p.phone, p.sms_opt_in,
                    pr.risk, pr.risk_band, pr.reasons, pr.model_version, pr.scored_at
             FROM appointments a JOIN slots s USING (slot_id) JOIN clinicians c USING (clinician_id)
             JOIN clinics cl ON cl.clinic_id = a.clinic_id JOIN patients p USING (patient_id)
             JOIN predictions pr ON pr.prediction_id = (SELECT MAX(prediction_id) FROM predictions WHERE appointment_id = a.appointment_id)
             WHERE a.status IN ('booked','confirmed') AND date(s.start_time) = ?"""
    params: list = [day]
    if clinic_id is not None:
        check_clinic(user, clinic_id)
        sql += " AND a.clinic_id = ?"; params.append(clinic_id)
    scope = clinic_scope(user)
    if scope is not None:
        sql += f" AND a.clinic_id IN ({','.join('?' * len(scope)) or 'NULL'})"; params += sorted(scope)
    items = rows(conn, sql + " ORDER BY pr.risk DESC", tuple(params))
    k = math.ceil(len(items) * share) if items else 0
    for i, it in enumerate(items):
        it["contact"] = i < k
        it["suggested_action"] = ACTION[it["risk_band"]] if it["contact"] else "Standard reminder only"
        if user["role"] not in IDENTIFIED_ROLES:          # analysts see de-identified rows
            it["patient_name"], it["phone"] = "(hidden)", None
    return {"kind": "ml_prediction", "day": day, "share_contacted": share, "count": len(items), "flagged": k,
            "expected_no_shows": round(sum(it["risk"] for it in items), 1),
            "note": "Risk is a prediction, not a certainty. The suggested action is a recommendation; staff decide. "
                    "Never use a score to refuse, delay or cancel care.",
            "items": items}
