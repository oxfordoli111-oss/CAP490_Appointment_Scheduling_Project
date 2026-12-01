import sqlite3

import pytest

from database import db


def test_schema_and_seed_counts(conn):
    counts = {t: db.one(conn, f"SELECT COUNT(*) AS n FROM {t}")["n"] for t in
              ["clinics", "users", "patients", "clinicians", "slots", "appointments", "predictions", "forecasts"]}
    assert counts["clinics"] == 4 and counts["patients"] == 600 and counts["clinicians"] == 12
    assert counts["slots"] > 5000 and counts["appointments"] > 3000
    assert counts["predictions"] > 0 and counts["forecasts"] == 40      # 4 clinics x 10 business days


def test_synthetic_no_show_rate_is_realistic(conn):
    r = db.one(conn, "SELECT AVG(status = 'no_show') AS rate FROM appointments WHERE status IN ('attended','no_show')")
    assert 0.12 < r["rate"] < 0.30


def test_database_refuses_second_active_booking_on_same_slot(conn):
    a = db.one(conn, "SELECT * FROM appointments WHERE status <> 'cancelled' LIMIT 1")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO appointments (slot_id, patient_id, clinic_id, status, booked_at) VALUES (?,?,?,?,?)",
                     (a["slot_id"], a["patient_id"], a["clinic_id"], "booked", "2026-05-01 09:00"))


def test_clinician_cannot_have_two_slots_at_same_time(conn):
    s = db.one(conn, "SELECT * FROM slots LIMIT 1")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO slots (clinic_id, clinician_id, start_time, end_time) VALUES (?,?,?,?)",
                     (s["clinic_id"], s["clinician_id"], s["start_time"], s["end_time"]))


def test_foreign_keys_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO appointments (slot_id, patient_id, clinic_id, status, booked_at) VALUES (999999, 1, 1, 'booked', 'x')")


def test_no_real_looking_phone_numbers(conn):
    phones = [r["phone"] for r in db.rows(conn, "SELECT phone FROM patients")]
    assert all(p.startswith("+000-555-01") for p in phones)
