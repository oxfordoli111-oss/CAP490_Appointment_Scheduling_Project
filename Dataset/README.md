# Data used in this project

## 1. Public data: Medical Appointment No Shows
- **Source:** Hoppen, J. (n.d.). *Medical appointment no shows* [Data set]. Kaggle. https://www.kaggle.com/datasets/joniarroba/noshowappointments. Check the licence on the Kaggle page before reusing the data; it is used here for non-commercial academic work with attribution.
- **What it is:** 110,527 de-identified appointments (2016) from public facilities in Vitória, Brazil. In the raw file, `No-show = "Yes"` means the patient **did not** attend. `Neighbourhood` is the **location of the facility** where the appointment takes place (81 locations).
- **File here:** `public_noshow/appointments_clean.csv.gz` (109,899 rows after cleaning; patient ID removed). History columns `prior_appts` and `prior_noshows` count only visits that finished **before** each appointment.
- **Cleaning:** removed 617 duplicate bookings, 5 bookings dated before they were made, 5 ages above 110 and 1 negative age.
- **Limits:** one city, one public system, 27 appointment days, no appointment times, no specialty or clinician. It shows the method works; it does **not** validate the model for any other network.
- **Used for:** training and testing the no-show model (`machine_learning/train_public.py`) and testing the forecasting methods per clinic location (`forecasting/run_public_forecast.py`).

## 2. Synthetic demonstration data
- Created by `Source_Code/database/synthetic.py` when you run `python -m database.init_db`.
- 4 clinics, 12 clinicians (some work at two clinics), 2,400 invented patients, about 22,000 slots and 15,000 appointments over 16 weeks back and 3 weeks ahead of today.
- **No real person is represented.** Names are random combinations; phone numbers use the fictional `+000-555-01xx` range.
- Outcomes follow the public data's patterns (waiting time, age, earlier no-shows), so the model and dashboard behave realistically. Because outcomes were generated with the model's own formula, accuracy on synthetic data is **not** evidence of real-world performance.
- `synthetic_sample_data/` contains small CSV extracts (clinics, clinicians, 300 patients and their appointments) so the structure can be seen without running anything.

## 3. Data a real deployment would need
At least two years of daily bookings per clinic, specialty, clinician and slot length; appointment **times**; cancellations and reschedules with timestamps; waiting-list and turned-away requests (true demand); holidays and closures; reminder logs (sent, delivered, replied).
