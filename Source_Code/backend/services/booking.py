"""Booking operations: availability, create, cancel, confirm, record outcome.

These are REAL operations on the booking record. They never call the machine learning model,
so booking keeps working even if prediction is unavailable.

Double-booking protection has three layers:
 1. the write lock taken by `transaction()` (BEGIN IMMEDIATE) serialises concurrent bookings;
 2. inside the transaction the slot, the patient's other appointments and the clinician's
    calendar are checked;
 3. the database's partial unique index allows only one non-cancelled appointment per slot,
    so even a coding mistake cannot store two.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from backend.security import check_clinic, clinic_scope, require
from backend.services import audit
from backend.services.errors import Conflict, NotFound, ValidationFailed
from database.db import now_str, one, rows, transaction

ACTIVE = ("booked", "confirmed")


def _scope_sql(user: dict, column: str = "s.clinic_id") -> tuple[str, list]:
    scope = clinic_scope(user)
    if scope is None:
        return "", []
    if not scope:
        return " AND 1=0", []
    return f" AND {column} IN ({','.join('?' * len(scope))})", sorted(scope)


def _check_day(day: str) -> str:
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except (TypeError, ValueError):
        raise ValidationFailed("day must be in YYYY-MM-DD format")
    return day


def list_clinics(conn) -> list[dict]:
    return rows(conn, "SELECT clinic_id, code, name, rooms, opens_at, closes_at FROM clinics ORDER BY clinic_id")


def list_clinicians(conn, clinic_id: int | None = None) -> list[dict]:
    if clinic_id is None:
        return rows(conn, "SELECT * FROM clinicians ORDER BY full_name")
    return rows(conn, """SELECT DISTINCT c.* FROM clinicians c JOIN slots s USING (clinician_id)
                         WHERE s.clinic_id = ? ORDER BY c.full_name""", (clinic_id,))


def availability(conn, user: dict, day: str, clinic_id: int | None = None, clinician_id: int | None = None,
                 specialty: str | None = None, now: str | None = None) -> list[dict]:
    """Free, open, future slots on one day (all permitted clinics unless clinic_id is given)."""
    require(user, "view_availability")
    _check_day(day)
    sql = """SELECT s.slot_id, s.clinic_id, cl.name AS clinic, s.clinician_id, c.full_name AS clinician,
                    c.specialty, s.start_time, s.end_time
             FROM slots s JOIN clinicians c USING (clinician_id) JOIN clinics cl ON cl.clinic_id = s.clinic_id
             WHERE s.status = 'open' AND date(s.start_time) = ? AND s.start_time > ?
               AND NOT EXISTS (SELECT 1 FROM appointments a WHERE a.slot_id = s.slot_id AND a.status <> 'cancelled')"""
    params: list = [day, now or now_str()]
    if clinic_id is not None:
        check_clinic(user, clinic_id)
        sql += " AND s.clinic_id = ?"; params.append(clinic_id)
    if clinician_id is not None:
        sql += " AND s.clinician_id = ?"; params.append(clinician_id)
    if specialty:
        sql += " AND c.specialty = ?"; params.append(specialty)
    extra, p = _scope_sql(user)
    return rows(conn, sql + extra + " ORDER BY s.start_time, cl.name", tuple(params + p))


def availability_summary(conn, user: dict, start_day: str, days: int = 7, now: str | None = None) -> list[dict]:
    """Cross-clinic view for administrators: open vs booked slots per clinic per day."""
    require(user, "view_availability")
    _check_day(start_day)
    if not 1 <= days <= 31:
        raise ValidationFailed("days must be between 1 and 31")
    end_day = (datetime.strptime(start_day, "%Y-%m-%d") + timedelta(days=days)).strftime("%Y-%m-%d")
    extra, p = _scope_sql(user)
    return rows(conn, f"""
        SELECT date(s.start_time) AS day, s.clinic_id, cl.name AS clinic, COUNT(*) AS total_slots,
               SUM(CASE WHEN a.appointment_id IS NULL THEN 0 ELSE 1 END) AS booked,
               SUM(CASE WHEN a.appointment_id IS NULL AND s.start_time > ? THEN 1 ELSE 0 END) AS free_bookable
        FROM slots s JOIN clinics cl ON cl.clinic_id = s.clinic_id
        LEFT JOIN appointments a ON a.slot_id = s.slot_id AND a.status <> 'cancelled'
        WHERE s.status = 'open' AND date(s.start_time) >= ? AND date(s.start_time) < ? {extra}
        GROUP BY day, s.clinic_id ORDER BY day, s.clinic_id""", tuple([now or now_str(), start_day, end_day] + p))


def get_appointment(conn, appointment_id: int) -> dict:
    appt = one(conn, """SELECT a.*, s.start_time, s.end_time, s.clinician_id, c.full_name AS clinician,
                               cl.name AS clinic, p.first_name || ' ' || p.last_name AS patient_name, p.mrn
                        FROM appointments a JOIN slots s USING (slot_id) JOIN clinicians c USING (clinician_id)
                        JOIN clinics cl ON cl.clinic_id = a.clinic_id JOIN patients p USING (patient_id)
                        WHERE a.appointment_id = ?""", (appointment_id,))
    if not appt:
        raise NotFound(f"appointment {appointment_id} not found")
    return appt


def _set_status(conn, appt: dict, new: str, user: dict, **extra) -> None:
    sets = ", ".join(["status = ?"] + [f"{k} = ?" for k in extra])
    conn.execute(f"UPDATE appointments SET {sets} WHERE appointment_id = ?",
                 (new, *extra.values(), appt["appointment_id"]))
    conn.execute("""INSERT INTO appointment_status_history (appointment_id, old_status, new_status, changed_at, changed_by)
                    VALUES (?,?,?,?,?)""", (appt["appointment_id"], appt["status"], new, now_str(), user["user_id"]))


def create_appointment(conn, user: dict, slot_id: int, patient_id: int, now: str | None = None) -> dict:
    require(user, "book")
    now = now or now_str()
    try:
        with transaction(conn):
            slot = one(conn, "SELECT * FROM slots WHERE slot_id = ?", (slot_id,))
            if not slot:
                raise NotFound(f"slot {slot_id} not found")
            check_clinic(user, slot["clinic_id"])
            if slot["status"] != "open":
                raise Conflict("this slot is blocked and cannot be booked")
            if slot["start_time"] <= now:
                raise ValidationFailed("this slot is in the past")
            if not one(conn, "SELECT 1 FROM patients WHERE patient_id = ?", (patient_id,)):
                raise NotFound(f"patient {patient_id} not found")
            if one(conn, "SELECT 1 FROM appointments WHERE slot_id = ? AND status <> 'cancelled'", (slot_id,)):
                raise Conflict("this slot has just been booked by someone else; please choose another")
            clash = one(conn, """SELECT a.appointment_id, s.start_time, cl.name AS clinic
                                 FROM appointments a JOIN slots s USING (slot_id) JOIN clinics cl ON cl.clinic_id = a.clinic_id
                                 WHERE a.patient_id = ? AND a.status IN ('booked','confirmed')
                                   AND s.start_time < ? AND s.end_time > ?""",
                        (patient_id, slot["end_time"], slot["start_time"]))
            if clash:
                raise Conflict(f"patient already has an overlapping appointment at {clash['clinic']} ({clash['start_time']})")
            same_day = one(conn, """SELECT a.appointment_id FROM appointments a JOIN slots s USING (slot_id)
                                    WHERE a.patient_id = ? AND a.status IN ('booked','confirmed') AND s.clinician_id = ?
                                      AND date(s.start_time) = date(?)""",
                           (patient_id, slot["clinician_id"], slot["start_time"]))
            if same_day:
                raise Conflict("patient already has an appointment with this clinician on this day")
            cur = conn.execute("""INSERT INTO appointments (slot_id, patient_id, clinic_id, status, booked_at, booked_by)
                                  VALUES (?,?,?,?,?,?)""", (slot_id, patient_id, slot["clinic_id"], "booked", now, user["user_id"]))
            appt_id = cur.lastrowid
            conn.execute("""INSERT INTO appointment_status_history (appointment_id, old_status, new_status, changed_at, changed_by)
                            VALUES (?,?,?,?,?)""", (appt_id, None, "booked", now, user["user_id"]))
            audit.log(conn, user["user_id"], "create", "appointment", appt_id, {"slot_id": slot_id, "patient_id": patient_id})
    except sqlite3.IntegrityError:
        # last line of defence: the unique index refused a second active booking for this slot
        raise Conflict("this slot has just been booked by someone else; please choose another")
    return {"kind": "booking_operation", "appointment": get_appointment(conn, appt_id)}


def cancel_appointment(conn, user: dict, appointment_id: int, reason: str = "", now: str | None = None) -> dict:
    require(user, "cancel")
    now = now or now_str()
    with transaction(conn):
        appt = get_appointment(conn, appointment_id)
        check_clinic(user, appt["clinic_id"])
        if appt["status"] not in ACTIVE:
            raise Conflict(f"only booked or confirmed appointments can be cancelled (status is {appt['status']})")
        if appt["start_time"] <= now:
            raise ValidationFailed("past appointments cannot be cancelled; record the outcome instead")
        _set_status(conn, appt, "cancelled", user, cancelled_at=now, cancel_reason=(reason or "")[:200])
        audit.log(conn, user["user_id"], "cancel", "appointment", appointment_id, {"reason": reason})
    return {"kind": "booking_operation", "appointment": get_appointment(conn, appointment_id),
            "message": "Appointment cancelled; the slot is free again."}


def confirm_appointment(conn, user: dict, appointment_id: int) -> dict:
    require(user, "confirm")
    with transaction(conn):
        appt = get_appointment(conn, appointment_id)
        check_clinic(user, appt["clinic_id"])
        if appt["status"] != "booked":
            raise Conflict(f"only booked appointments can be confirmed (status is {appt['status']})")
        _set_status(conn, appt, "confirmed", user)
        audit.log(conn, user["user_id"], "confirm", "appointment", appointment_id)
    return {"kind": "booking_operation", "appointment": get_appointment(conn, appointment_id)}


def record_outcome(conn, user: dict, appointment_id: int, outcome: str, now: str | None = None) -> dict:
    """After the visit time: mark attended or no_show. This is the label the model learns from."""
    require(user, "record_outcome")
    if outcome not in ("attended", "no_show"):
        raise ValidationFailed("outcome must be 'attended' or 'no_show'")
    with transaction(conn):
        appt = get_appointment(conn, appointment_id)
        check_clinic(user, appt["clinic_id"])
        if appt["status"] not in ACTIVE:
            raise Conflict(f"outcome already recorded or appointment cancelled (status is {appt['status']})")
        if appt["start_time"] > (now or now_str()):
            raise ValidationFailed("the outcome can only be recorded after the appointment time")
        _set_status(conn, appt, outcome, user)
        audit.log(conn, user["user_id"], "record_outcome", "appointment", appointment_id, {"outcome": outcome})
    return {"kind": "booking_operation", "appointment": get_appointment(conn, appointment_id)}


def list_appointments(conn, user: dict, day: str, clinic_id: int | None = None, status: str | None = None) -> list[dict]:
    require(user, "view_appointments")
    _check_day(day)
    sql = """SELECT a.appointment_id, a.status, a.booked_at, a.clinic_id, cl.name AS clinic, s.start_time, s.end_time,
                    c.full_name AS clinician, a.patient_id, p.mrn, p.first_name || ' ' || p.last_name AS patient_name
             FROM appointments a JOIN slots s USING (slot_id) JOIN clinicians c USING (clinician_id)
             JOIN clinics cl ON cl.clinic_id = a.clinic_id JOIN patients p USING (patient_id)
             WHERE date(s.start_time) = ?"""
    params: list = [day]
    if clinic_id is not None:
        check_clinic(user, clinic_id)
        sql += " AND a.clinic_id = ?"; params.append(clinic_id)
    if status:
        sql += " AND a.status = ?"; params.append(status)
    extra, p = _scope_sql(user, "a.clinic_id")
    return rows(conn, sql + extra + " ORDER BY s.start_time", tuple(params + p))
