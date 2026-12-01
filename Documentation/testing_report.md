# Testing Report

> **Update (1 December 2026):** the student ran the full suite on a Windows laptop (Python 3.13.7, packages installed from `requirements.txt`). Result: **56 passed, 1 warning** (a harmless Starlette/httpx deprecation notice). This includes the 6 API tests that could not run in the build environment. The API started and its docs page responded with HTTP 200.

**Environment used for testing:** Linux, Python 3.13, pandas 3.0, scikit-learn 1.9, pytest 9.1.
FastAPI, Streamlit, Plotly, XGBoost and statsmodels **could not be installed** in this environment (package downloads were blocked), so those layers were checked as described below and must be run once on your computer.

## What was run, from a fresh unzip of the final package

| Check | Command (from `Source_Code`) | Result |
|---|---|---|
| Create demo database | `python -m database.init_db` | ✅ 4 clinics, 12 clinicians, 2,400 synthetic patients, 22,008 slots, 15,391 appointments; past no-show rate 19.7%; 880 upcoming bookings scored; 40 forecast rows |
| Automated tests | `python -m pytest` | ✅ **50 passed, 1 skipped**. The skipped file is `tests/test_api.py` (6 API tests), reason: FastAPI not installed |
| Retrain and evaluate model | `python -m machine_learning.train_public` | ✅ Reproduces the reported results (gradient boosting AUC 0.726; logistic regression 0.719) |
| Forecast evaluation | `python -m forecasting.run_public_forecast` | ✅ Reproduces the reported results (same-weekday average: network MAPE 4.9%, per-clinic WAPE 16.0%) |
| Syntax of every file | `python -m compileall .` | ✅ |
| Static check for undefined names and unused code | `ruff check --select F,E9` | ✅ All checks passed |
| Booking page in a real browser | Headless Chromium loading `frontend/index.html`, with API responses supplied by the real service layer and demo database | ✅ Sign-in, slot list (29 free slots), patient search, slot and patient selection, appointment list with risk bands; **no JavaScript errors** |

## What the tests cover

| Area | Examples |
|---|---|
| Database rules | One active booking per slot enforced by the database; a clinician cannot have two slots at once; foreign keys; fictional phone numbers only |
| Booking rules | Double booking refused; **8 simultaneous booking attempts → exactly 1 succeeds**; overlapping appointments across clinics refused; cancellation frees the slot; past slots refused; outcomes only after the visit; possible-duplicate patient warning |
| Security | Password hashing; token tampering and expiry; permission matrix by role; clinic scope; receptionists see only their own clinic; analysts see hidden names |
| Machine learning | Feature validation; saved model loads and ranks long waits as higher risk; reasons never mention gender; patient history uses only earlier finished visits; scoring never changes a booking; contact list flags exactly the top share |
| Forecasting and planning | Each method recovers a clean weekly pattern; error metrics; SARIMA refuses short histories; staff-plan arithmetic matches the hand calculation (3,437 visits → 191 clinicians, 144 rooms); plans and forecasts respect clinic scope; reports |
| Dashboard helpers | Output labels distinguish booking record, prediction and recommendation; availability matrix; staffing gap messages |

## What you should run on your computer
After `pip install -r requirements.txt`:
1. `python -m pytest`. Expected: **56 passed** (the 50 above plus the 6 API tests).
2. `uvicorn backend.main:app --reload`, then open http://127.0.0.1:8000 and book and cancel an appointment.
3. `streamlit run dashboard/app.py` and open each tab.

If anything fails, the error message and the troubleshooting table in `installation_guide.md` should point to the cause. The API and dashboard code passed the syntax and undefined-name checks, but they have **not been executed** in the build environment.
