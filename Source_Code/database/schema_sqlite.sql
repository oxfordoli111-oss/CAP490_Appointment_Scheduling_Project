-- Multi-clinic scheduling schema (SQLite prototype).
-- The PostgreSQL version for a real deployment is in schema_postgres.sql.
-- Every operational table carries clinic_id so one shared database can serve all clinics.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clinics (
    clinic_id      INTEGER PRIMARY KEY,
    code           TEXT NOT NULL UNIQUE,              -- short code, e.g. NOR
    name           TEXT NOT NULL UNIQUE,
    rooms          INTEGER NOT NULL CHECK (rooms > 0),
    opens_at       TEXT NOT NULL DEFAULT '09:00',
    closes_at      TEXT NOT NULL DEFAULT '17:00'
);

CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY,
    username       TEXT NOT NULL UNIQUE,
    full_name      TEXT NOT NULL,
    role           TEXT NOT NULL CHECK (role IN ('receptionist','clinician','clinic_manager',
                                                 'network_manager','data_analyst','admin')),
    password_hash  TEXT NOT NULL,
    is_active      INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

-- Which clinics a user may see. Network-wide roles are not limited by this table.
CREATE TABLE IF NOT EXISTS user_clinics (
    user_id        INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    clinic_id      INTEGER NOT NULL REFERENCES clinics(clinic_id),
    PRIMARY KEY (user_id, clinic_id)
);

-- Master patient index: one row per real (here: synthetic) person for the whole network.
CREATE TABLE IF NOT EXISTS patients (
    patient_id     INTEGER PRIMARY KEY,
    mrn            TEXT NOT NULL UNIQUE,              -- network medical record number
    first_name     TEXT NOT NULL,
    last_name      TEXT NOT NULL,
    birth_date     TEXT NOT NULL,                     -- YYYY-MM-DD
    gender         TEXT NOT NULL CHECK (gender IN ('F','M')),
    phone          TEXT,
    sms_opt_in     INTEGER NOT NULL DEFAULT 1 CHECK (sms_opt_in IN (0,1)),
    hypertension   INTEGER NOT NULL DEFAULT 0 CHECK (hypertension IN (0,1)),
    diabetes       INTEGER NOT NULL DEFAULT 0 CHECK (diabetes IN (0,1)),
    alcoholism     INTEGER NOT NULL DEFAULT 0 CHECK (alcoholism IN (0,1)),
    handicap       INTEGER NOT NULL DEFAULT 0 CHECK (handicap BETWEEN 0 AND 4),
    created_at     TEXT NOT NULL,
    UNIQUE (first_name, last_name, birth_date, phone)  -- blocks exact duplicate registrations
);

CREATE TABLE IF NOT EXISTS clinicians (
    clinician_id   INTEGER PRIMARY KEY,
    full_name      TEXT NOT NULL,
    specialty      TEXT NOT NULL
);

-- One bookable time. A clinician has one calendar across all clinics.
CREATE TABLE IF NOT EXISTS slots (
    slot_id        INTEGER PRIMARY KEY,
    clinic_id      INTEGER NOT NULL REFERENCES clinics(clinic_id),
    clinician_id   INTEGER NOT NULL REFERENCES clinicians(clinician_id),
    start_time     TEXT NOT NULL,                     -- YYYY-MM-DD HH:MM
    end_time       TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','blocked')),
    CHECK (end_time > start_time),
    UNIQUE (clinician_id, start_time)                 -- a clinician cannot be in two places at once
);
CREATE INDEX IF NOT EXISTS ix_slots_clinic_time ON slots (clinic_id, start_time);

CREATE TABLE IF NOT EXISTS appointments (
    appointment_id INTEGER PRIMARY KEY,
    slot_id        INTEGER NOT NULL REFERENCES slots(slot_id),
    patient_id     INTEGER NOT NULL REFERENCES patients(patient_id),
    clinic_id      INTEGER NOT NULL REFERENCES clinics(clinic_id),
    status         TEXT NOT NULL CHECK (status IN ('booked','confirmed','cancelled','attended','no_show')),
    booked_at      TEXT NOT NULL,
    booked_by      INTEGER REFERENCES users(user_id),
    cancelled_at   TEXT,
    cancel_reason  TEXT
);
-- The key rule against double booking: only ONE non-cancelled appointment per slot.
CREATE UNIQUE INDEX IF NOT EXISTS ux_one_active_booking_per_slot
    ON appointments (slot_id) WHERE status <> 'cancelled';
CREATE INDEX IF NOT EXISTS ix_appt_patient ON appointments (patient_id);
CREATE INDEX IF NOT EXISTS ix_appt_clinic ON appointments (clinic_id, status);

CREATE TABLE IF NOT EXISTS appointment_status_history (
    history_id     INTEGER PRIMARY KEY,
    appointment_id INTEGER NOT NULL REFERENCES appointments(appointment_id),
    old_status     TEXT,
    new_status     TEXT NOT NULL,
    changed_at     TEXT NOT NULL,
    changed_by     INTEGER REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS reminders (
    reminder_id    INTEGER PRIMARY KEY,
    appointment_id INTEGER NOT NULL REFERENCES appointments(appointment_id),
    channel        TEXT NOT NULL CHECK (channel IN ('sms','phone')),
    status         TEXT NOT NULL CHECK (status IN ('planned','sent','confirmed','no_answer','cancelled_by_patient')),
    created_at     TEXT NOT NULL,
    created_by     INTEGER REFERENCES users(user_id)
);

-- Machine learning output. Kept separate from bookings: a prediction never changes a booking.
CREATE TABLE IF NOT EXISTS predictions (
    prediction_id  INTEGER PRIMARY KEY,
    appointment_id INTEGER NOT NULL REFERENCES appointments(appointment_id),
    model_version  TEXT NOT NULL,
    risk           REAL NOT NULL CHECK (risk BETWEEN 0 AND 1),
    risk_band      TEXT NOT NULL CHECK (risk_band IN ('Low','Medium','High')),
    reasons        TEXT NOT NULL,                     -- plain-language reasons, '; ' separated
    scored_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_pred_appt ON predictions (appointment_id, scored_at);

CREATE TABLE IF NOT EXISTS forecasts (
    forecast_id    INTEGER PRIMARY KEY,
    clinic_id      INTEGER NOT NULL REFERENCES clinics(clinic_id),
    forecast_date  TEXT NOT NULL,
    predicted      REAL NOT NULL,
    method         TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    UNIQUE (clinic_id, forecast_date, method, created_at)
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id       INTEGER PRIMARY KEY,
    user_id        INTEGER REFERENCES users(user_id),
    action         TEXT NOT NULL,
    entity         TEXT NOT NULL,
    entity_id      TEXT,
    detail         TEXT,
    created_at     TEXT NOT NULL
);
