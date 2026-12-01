# CAP 490 Capstone: Multi-Clinic Appointment Scheduling with No-Show and Demand Prediction

**Project title:** Improving Outpatient Appointment Scheduling Using Machine Learning-Based Demand and No-Show Prediction: An Implementation Plan for a Multi-Clinic Health Network

This package holds the corrected academic papers (Weeks 2–6), the architecture investigations, and a runnable Visual Studio Code prototype. **All patient data in the prototype are synthetic.** The model is trained on a public, de-identified dataset.

## Folder guide

| Folder | Contents |
|---|---|
| `Academic_Documents/Week_2` … `Week_6` | Corrected Word papers, plus the combined Phase 1–5 paper and the updated risk register |
| `System_Architecture/` | `booking_architecture.md` (why one shared booking system), `hosting_architecture.md` (managed cloud design and costs), diagrams |
| `Source_Code/` | `backend/` (FastAPI and services), `database/` (schemas, synthetic data), `machine_learning/`, `forecasting/`, `dashboard/` (Streamlit), `frontend/` (booking page), `tests/` |
| `Dataset/` | Cleaned public data (`public_noshow/`), synthetic sample CSVs, data notes |
| `Documentation/` | Stage 1–3 assessment, correction log, requirements, database design, installation guide, testing report |

## Quick start
Full steps, including Windows commands, are in `Documentation/installation_guide.md`.

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd Source_Code
python -m database.init_db        # prints the demo password
python -m pytest                  # 56 tests
uvicorn backend.main:app --reload # booking page: http://127.0.0.1:8000
streamlit run dashboard/app.py    # second terminal: http://localhost:8501
```

## What the prototype does

| Feature | Output type |
|---|---|
| Clinic selection, free-slot search, booking, cancellation, confirmation, outcome recording | **Booking operation** (real record) |
| Patient search and registration with duplicate warning | Booking operation |
| Cross-clinic availability view | Booking operation |
| No-show risk per booking (at booking time and nightly), with plain reasons | **ML prediction** |
| Contact list limited to staff capacity, with a suggested action | ML prediction + **recommendation** |
| Booked-volume forecast per clinic (10 business days) and accuracy check | ML prediction |
| Staff and resource plan with gap alerts | **Management recommendation** |
| Clinic reports, model card, live calibration check, audit log | Report |

**Safeguards:** booking never waits for the model; predictions never change a booking; every API response carries a `kind` field; role-based access with clinic scope; analysts see de-identified rows; all actions audited.

## Key results (public data, test week 1–8 June 2016, 26,368 appointments)
- No-show model (logistic regression, deployed): ROC-AUC 0.719, PR-AUC 0.311 (random guessing: 0.184). Contacting the top 25% of bookings reaches 44% of no-shows.
- Calibration corrected: average predicted risk 21.7% → **18.4%** (actual 18.4%).
- Forecast per clinic location (54 locations): same-weekday average, weighted error (WAPE) 16.0%. Network total: MAPE 4.9%.
- Fairness: flag rates follow each age group's risk, but recall for patients aged 65 and over is only 6%. This is reported and discussed in Phase 3.

## Limitations
- Public data: one city, 2016, 27 days. This shows the method works; it does **not** validate the model for any other network.
- Synthetic outcomes were generated with the model's own formula, so accuracy on demo data is not evidence of real-world performance.
- All 56 tests, including the API tests, pass on a Windows laptop. See `Documentation/testing_report.md`.
- Not production-ready: needs single sign-on, HTTPS, encryption at rest, an SMS gateway and PostgreSQL (see `hosting_architecture.md`).
