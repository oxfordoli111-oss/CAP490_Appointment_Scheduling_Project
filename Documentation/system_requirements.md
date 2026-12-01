# System Requirements

Requirements trace back to the Phase 1 objectives (O1–O5, see the corrected Phase 1 paper):
O1 reduce no-shows · O2 better slot use · O3 staffing matched to expected visits · O4 no group disadvantaged · O5 protect patient data.

## User roles

| Role | Can do | Sees |
|---|---|---|
| Receptionist | Search and register patients; view availability; book, confirm, cancel; record attended or no-show; view contact list | Own clinic(s), identified |
| Clinician | View availability and own schedule | Own clinic(s) |
| Clinic manager | Contact list, forecast, staff plan, reports, model card | Own clinic(s), identified |
| Network manager | Everything a clinic manager sees, for all clinics | All clinics; patient names hidden in the contact list |
| Data analyst | Run scoring and forecasts; forecast accuracy; reports; model card | All clinics, **de-identified** |
| System administrator | All of the above plus the audit log | All |

## Functional requirements

| ID | Requirement | Objective | Implemented in prototype |
|---|---|---|---|
| F1 | Show free slots by clinic, date, clinician or specialty | O2 | ✅ `GET /availability` |
| F2 | Network view of free and booked slots per clinic per day | O2 | ✅ `GET /availability/summary`, dashboard tab |
| F3 | Book a slot; refuse double booking, overlapping patient bookings and past slots | O2 | ✅ transaction + unique index (tested with 8 simultaneous attempts) |
| F4 | Cancel and confirm; the cancelled slot becomes bookable again | O2 | ✅ |
| F5 | Record attended or no-show after the visit time only | O1 | ✅ |
| F6 | Register and search patients; warn about possible duplicates | O5 | ✅ master patient index |
| F7 | Score each booking's no-show risk at booking time and nightly | O1 | ✅ instant + `score-upcoming` |
| F8 | Contact list ranked by risk, with reasons and a suggested action, limited to staff capacity | O1, O4 | ✅ |
| F9 | Forecast booked volume per clinic for the next 10 business days; show forecast accuracy | O3 | ✅ |
| F10 | Staff and resource plan per clinic and day with editable assumptions and gap alerts | O3 | ✅ |
| F11 | Clinic reports: bookings, attendance, no-show rate, slot use, cancellations | O1, O2 | ✅ |
| F12 | Model card with accuracy, calibration and fairness; live predicted-vs-actual check | O4 | ✅ |
| F13 | Every output labelled as booking record, prediction or recommendation | O4 | ✅ `kind` field + dashboard captions |
| F14 | Send SMS reminders | O1 | ⏸ Deferred: reminder records exist; no SMS gateway connected |
| F15 | Patient self-booking portal | O2 | ⏸ Deferred: staff booking page only |

## Non-functional requirements

| ID | Requirement | Target | Prototype status |
|---|---|---|---|
| N1 | Booking must not depend on the model | Booking works with scoring switched off | ✅ scoring runs after the booking commits |
| N2 | Availability during clinic hours | 99.5% (production) | Design: two app instances, database standby (see `hosting_architecture.md`) |
| N3 | Response time | Under 2 seconds for booking actions | ✅ locally, milliseconds |
| N4 | Security | HTTPS, SSO + MFA, role-based access, encryption, audit log | Prototype: signed tokens, PBKDF2 passwords, roles, clinic scope, audit log. HTTPS, SSO and encryption at rest are production items |
| N5 | Privacy | Minimum data; analysts de-identified; no clinical details in reminders | ✅ |
| N6 | Recovery | RPO ≤ 15 min, RTO ≤ 4 h (production) | Design only |
| N7 | Explainability | Each score shows up to 3 plain reasons | ✅ |
| N8 | Fairness monitoring | Flag rate, recall and precision by group, reviewed monthly | ✅ in the model card |
| N9 | Maintainability | Separate layers; automated tests; versioned model file | ✅ 50 tests (+6 API tests run on your machine) |
| N10 | Portability | Open standards (PostgreSQL, FHIR, containers) | ✅ PostgreSQL schema provided |

## Testing requirements

| Level | What | Where |
|---|---|---|
| Unit | Security, features, metrics, forecasting methods, plan arithmetic | `tests/test_security.py`, `test_ml.py`, `test_forecasting.py` |
| Integration | Booking rules on a real database, concurrency, scoring, reports | `tests/test_booking.py`, `test_database.py` |
| API end to end | Sign-in, booking flow, role limits, labels, validation | `tests/test_api.py` (needs FastAPI and httpx) |
| User acceptance (pilot) | Receptionists and managers complete scripted tasks | Phase 4 plan |
| Model validation | Accuracy, calibration and fairness on the Network's own data before go-live | Phase 4 go-live gate |
