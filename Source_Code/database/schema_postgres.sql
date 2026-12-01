-- PostgreSQL version of the schema for a real multi-clinic deployment.
-- Differences from the SQLite prototype:
--   * identity keys, TIMESTAMPTZ and DATE types, native enums via CHECK
--   * row-level security so staff only see rows for their clinics
--   * an exclusion constraint so a patient cannot hold two overlapping appointments
-- Load it with:  psql "$DATABASE_URL" -f schema_postgres.sql
-- Not executed in the prototype; kept as the documented migration path.

CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE clinics (
    clinic_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code          TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL UNIQUE,
    rooms         INT  NOT NULL CHECK (rooms > 0),
    opens_at      TIME NOT NULL DEFAULT '09:00',
    closes_at     TIME NOT NULL DEFAULT '17:00'
);

CREATE TABLE users (
    user_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('receptionist','clinician','clinic_manager',
                                                'network_manager','data_analyst','admin')),
    sso_subject   TEXT UNIQUE,              -- identity from single sign-on; no local passwords
    is_active     BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE user_clinics (
    user_id       BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
    clinic_id     BIGINT REFERENCES clinics(clinic_id),
    PRIMARY KEY (user_id, clinic_id)
);

CREATE TABLE patients (
    patient_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mrn           TEXT NOT NULL UNIQUE,
    first_name    TEXT NOT NULL,
    last_name     TEXT NOT NULL,
    birth_date    DATE NOT NULL,
    gender        TEXT NOT NULL CHECK (gender IN ('F','M')),
    phone         TEXT,
    sms_opt_in    BOOLEAN NOT NULL DEFAULT TRUE,
    hypertension  BOOLEAN NOT NULL DEFAULT FALSE,
    diabetes      BOOLEAN NOT NULL DEFAULT FALSE,
    alcoholism    BOOLEAN NOT NULL DEFAULT FALSE,
    handicap      SMALLINT NOT NULL DEFAULT 0 CHECK (handicap BETWEEN 0 AND 4),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE clinicians (
    clinician_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name     TEXT NOT NULL,
    specialty     TEXT NOT NULL
);

CREATE TABLE slots (
    slot_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    clinic_id     BIGINT NOT NULL REFERENCES clinics(clinic_id),
    clinician_id  BIGINT NOT NULL REFERENCES clinicians(clinician_id),
    period        TSTZRANGE NOT NULL,
    status        TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','blocked')),
    -- a clinician cannot have two overlapping slots anywhere in the network
    EXCLUDE USING gist (clinician_id WITH =, period WITH &&)
);

CREATE TABLE appointments (
    appointment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slot_id        BIGINT NOT NULL REFERENCES slots(slot_id),
    patient_id     BIGINT NOT NULL REFERENCES patients(patient_id),
    clinic_id      BIGINT NOT NULL REFERENCES clinics(clinic_id),
    period         TSTZRANGE NOT NULL,         -- copied from the slot for the overlap rule
    status         TEXT NOT NULL CHECK (status IN ('booked','confirmed','cancelled','attended','no_show')),
    booked_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    booked_by      BIGINT REFERENCES users(user_id),
    cancelled_at   TIMESTAMPTZ,
    cancel_reason  TEXT,
    -- a patient cannot hold two overlapping active appointments in any clinic
    EXCLUDE USING gist (patient_id WITH =, period WITH &&) WHERE (status <> 'cancelled')
);
CREATE UNIQUE INDEX ux_one_active_booking_per_slot ON appointments (slot_id) WHERE status <> 'cancelled';

CREATE TABLE appointment_status_history (
    history_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id BIGINT NOT NULL REFERENCES appointments(appointment_id),
    old_status     TEXT,
    new_status     TEXT NOT NULL,
    changed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    changed_by     BIGINT REFERENCES users(user_id)
);

CREATE TABLE reminders (
    reminder_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id BIGINT NOT NULL REFERENCES appointments(appointment_id),
    channel        TEXT NOT NULL CHECK (channel IN ('sms','phone')),
    status         TEXT NOT NULL CHECK (status IN ('planned','sent','confirmed','no_answer','cancelled_by_patient')),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by     BIGINT REFERENCES users(user_id)
);

CREATE TABLE predictions (
    prediction_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id BIGINT NOT NULL REFERENCES appointments(appointment_id),
    model_version  TEXT NOT NULL,
    risk           NUMERIC(5,4) NOT NULL CHECK (risk BETWEEN 0 AND 1),
    risk_band      TEXT NOT NULL CHECK (risk_band IN ('Low','Medium','High')),
    reasons        TEXT NOT NULL,
    scored_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE forecasts (
    forecast_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    clinic_id      BIGINT NOT NULL REFERENCES clinics(clinic_id),
    forecast_date  DATE NOT NULL,
    predicted      NUMERIC(10,2) NOT NULL,
    method         TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
    audit_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id        BIGINT REFERENCES users(user_id),
    action         TEXT NOT NULL,
    entity         TEXT NOT NULL,
    entity_id      TEXT,
    detail         TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Row-level security: the API sets app.user_id per request; staff only see their clinics.
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
CREATE POLICY clinic_scope ON appointments
    USING (clinic_id IN (SELECT clinic_id FROM user_clinics
                         WHERE user_id = current_setting('app.user_id')::BIGINT)
           OR EXISTS (SELECT 1 FROM users u WHERE u.user_id = current_setting('app.user_id')::BIGINT
                      AND u.role IN ('network_manager','data_analyst','admin')));
