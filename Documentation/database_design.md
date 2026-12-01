# Database Design

![Entity relationship diagram](diagrams/database_erd.png)

**Principle:** one shared database for the whole network. Operational rows carry `clinic_id`, and access is limited by role and clinic. In the PostgreSQL version this is enforced by row-level security.

| Table | Purpose | Key rules |
|---|---|---|
| `clinics` | The network's clinics | unique code and name; rooms > 0 |
| `users`, `user_clinics` | Staff accounts and which clinics they may see | role must be one of six; passwords hashed (PBKDF2); production uses single sign-on |
| `patients` | Master patient index (one row per person) | unique MRN; exact-duplicate guard on name + birth date + phone; possible-duplicate warning in the service |
| `clinicians` | Clinicians, with one calendar across clinics | — |
| `slots` | Bookable times | **UNIQUE (clinician_id, start_time)**: a clinician cannot be in two places at once (PostgreSQL: exclusion constraint on overlapping time ranges) |
| `appointments` | The booking record | **partial unique index: one non-cancelled appointment per slot**; status ∈ booked, confirmed, cancelled, attended, no_show |
| `appointment_status_history` | Every status change, who and when | append-only |
| `reminders` | Planned or sent reminders and replies | channel ∈ sms, phone |
| `predictions` | Risk score per appointment per model version | separate from bookings; a prediction never changes a booking |
| `forecasts` | Booked-volume forecast per clinic and day | method and run time stored |
| `audit_log` | Sign-ins, views, changes, exports | append-only |

## How double booking is prevented
1. The service opens the transaction with `BEGIN IMMEDIATE`, so concurrent bookings are handled one after another.
2. Inside the transaction it checks the slot, the patient's overlapping appointments (any clinic) and the clinician on the same day.
3. The partial unique index rejects a second active booking even if step 2 were skipped. `tests/test_booking.py::test_concurrent_bookings_only_one_wins` fires 8 simultaneous bookings at one slot: exactly 1 succeeds.

## Migration path to PostgreSQL
`database/schema_postgres.sql` is the production schema. It uses identity keys, `TIMESTAMPTZ`, time-range exclusion constraints for clinicians and patients, and row-level security. The service layer uses plain SQL with `?` placeholders. Moving to PostgreSQL means switching the driver (for example psycopg) and its `%s` placeholders, or adopting SQLAlchemy. The prototype does not execute this file.
