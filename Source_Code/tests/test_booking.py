import threading

import pytest

from backend.services import booking, patients
from backend.services.errors import Conflict, Forbidden, ValidationFailed
from database import db
from tests.conftest import NOW


def free_slot(conn, clinic_id, day="2026-06-03"):
    return booking.availability(conn, {"role": "admin", "clinic_ids": set(), "user_id": 1}, day, clinic_id, now=NOW)[0]


def free_patient(conn, start):
    """A patient with no appointment that day."""
    return db.one(conn, """SELECT patient_id FROM patients WHERE patient_id NOT IN (
                           SELECT a.patient_id FROM appointments a JOIN slots s USING (slot_id)
                           WHERE date(s.start_time) = date(?) AND a.status IN ('booked','confirmed')) LIMIT 1""", (start,))["patient_id"]


def test_book_then_double_book_is_refused(conn, users):
    rec = users["north.reception"]
    s = free_slot(conn, 1)
    p1 = free_patient(conn, s["start_time"])
    r = booking.create_appointment(conn, rec, s["slot_id"], p1, now=NOW)
    assert r["kind"] == "booking_operation" and r["appointment"]["status"] == "booked"
    p2 = db.one(conn, "SELECT patient_id FROM patients WHERE patient_id NOT IN (?) ORDER BY patient_id DESC LIMIT 1", (p1,))["patient_id"]
    with pytest.raises(Conflict, match="just been booked"):
        booking.create_appointment(conn, rec, s["slot_id"], p2, now=NOW)


def test_concurrent_bookings_only_one_wins(db_path, tmp_path, users):
    """Two receptionists press 'book' on the same slot at the same moment."""
    import shutil
    path = tmp_path / "race.db"
    c0 = db.connect(db_path); c0.execute("PRAGMA wal_checkpoint(FULL)"); c0.close()
    shutil.copy(db_path, path)
    c = db.connect(path)
    s = free_slot(c, 1)
    pats = [r["patient_id"] for r in db.rows(c, "SELECT patient_id FROM patients ORDER BY patient_id DESC LIMIT 8")]
    c.close()
    results, barrier = [], threading.Barrier(8)

    def attempt(pid):
        conn = db.connect(path)
        barrier.wait()
        try:
            booking.create_appointment(conn, users["admin"], s["slot_id"], pid, now=NOW)
            results.append("ok")
        except Conflict:
            results.append("conflict")
        finally:
            conn.close()

    threads = [threading.Thread(target=attempt, args=(p,)) for p in pats]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert results.count("ok") == 1 and results.count("conflict") == 7
    c = db.connect(path)
    assert db.one(c, "SELECT COUNT(*) AS n FROM appointments WHERE slot_id = ? AND status <> 'cancelled'", (s["slot_id"],))["n"] == 1


def test_patient_cannot_hold_overlapping_appointments_across_clinics(conn, users):
    admin = users["admin"]
    rows = db.rows(conn, """SELECT s1.slot_id AS a, s2.slot_id AS b, s1.start_time FROM slots s1 JOIN slots s2
                            ON s1.start_time = s2.start_time AND s1.clinic_id <> s2.clinic_id
                            WHERE s1.start_time > ? AND s1.status = 'open'
                              AND NOT EXISTS (SELECT 1 FROM appointments x WHERE x.slot_id = s1.slot_id AND x.status <> 'cancelled')
                              AND NOT EXISTS (SELECT 1 FROM appointments x WHERE x.slot_id = s2.slot_id AND x.status <> 'cancelled')
                            LIMIT 1""", (NOW,))
    pair = rows[0]
    pid = free_patient(conn, pair["start_time"])
    booking.create_appointment(conn, admin, pair["a"], pid, now=NOW)
    with pytest.raises(Conflict, match="overlapping"):
        booking.create_appointment(conn, admin, pair["b"], pid, now=NOW)


def test_cancel_frees_the_slot(conn, users):
    rec = users["north.reception"]
    s = free_slot(conn, 1)
    pid = free_patient(conn, s["start_time"])
    appt = booking.create_appointment(conn, rec, s["slot_id"], pid, now=NOW)["appointment"]
    assert s["slot_id"] not in [x["slot_id"] for x in booking.availability(conn, rec, "2026-06-03", 1, now=NOW)]
    booking.cancel_appointment(conn, rec, appt["appointment_id"], "patient asked", now=NOW)
    assert s["slot_id"] in [x["slot_id"] for x in booking.availability(conn, rec, "2026-06-03", 1, now=NOW)]
    again = booking.create_appointment(conn, rec, s["slot_id"], pid, now=NOW)
    assert again["appointment"]["status"] == "booked"
    hist = db.rows(conn, "SELECT new_status FROM appointment_status_history WHERE appointment_id = ? ORDER BY history_id", (appt["appointment_id"],))
    assert [h["new_status"] for h in hist] == ["booked", "cancelled"]


def test_past_slot_and_wrong_clinic_refused(conn, users):
    rec = users["north.reception"]
    past = db.one(conn, "SELECT slot_id FROM slots WHERE start_time < ? AND clinic_id = 1 LIMIT 1", (NOW,))
    with pytest.raises((ValidationFailed, Conflict)):
        booking.create_appointment(conn, rec, past["slot_id"], 1, now=NOW)
    other = free_slot(conn, 2)
    with pytest.raises(Forbidden):
        booking.create_appointment(conn, rec, other["slot_id"], 1, now=NOW)


def test_clinician_cannot_book(conn, users):
    s = free_slot(conn, 1)
    with pytest.raises(Forbidden):
        booking.create_appointment(conn, users["dr.sharma"], s["slot_id"], 1, now=NOW)


def test_outcome_only_after_visit(conn, users):
    rec = users["north.reception"]
    s = free_slot(conn, 1)
    pid = free_patient(conn, s["start_time"])
    appt = booking.create_appointment(conn, rec, s["slot_id"], pid, now=NOW)["appointment"]
    with pytest.raises(ValidationFailed):
        booking.record_outcome(conn, rec, appt["appointment_id"], "no_show", now=NOW)
    later = s["end_time"]
    r = booking.record_outcome(conn, rec, appt["appointment_id"], "no_show", now=later)
    assert r["appointment"]["status"] == "no_show"
    with pytest.raises(ValidationFailed):
        booking.record_outcome(conn, rec, appt["appointment_id"], "maybe", now=later)


def test_receptionist_sees_only_own_clinic(conn, users):
    rec = users["north.reception"]
    items = booking.availability_summary(conn, rec, "2026-06-01", 5, now=NOW)
    assert {i["clinic_id"] for i in items} == rec["clinic_ids"]
    net = booking.availability_summary(conn, users["network.manager"], "2026-06-01", 5, now=NOW)
    assert len({i["clinic_id"] for i in net}) == 4


def test_duplicate_patient_warning(conn, users):
    rec = users["north.reception"]
    existing = db.one(conn, "SELECT * FROM patients LIMIT 1")
    data = {"first_name": "Someone", "last_name": existing["last_name"], "birth_date": existing["birth_date"], "gender": "F"}
    with pytest.raises(Conflict, match="possible existing patient"):
        patients.create_patient(conn, rec, data)
    created = patients.create_patient(conn, rec, data, allow_possible_duplicate=True)
    assert created["mrn"].startswith("SYN")
    with pytest.raises(ValidationFailed):
        patients.create_patient(conn, rec, {**data, "birth_date": "2999-01-01"}, True)


def test_audit_written(conn, users):
    rec = users["north.reception"]
    s = free_slot(conn, 1)
    booking.create_appointment(conn, rec, s["slot_id"], free_patient(conn, s["start_time"]), now=NOW)
    assert db.one(conn, "SELECT COUNT(*) AS n FROM audit_log WHERE action = 'create' AND entity = 'appointment'")["n"] == 1
