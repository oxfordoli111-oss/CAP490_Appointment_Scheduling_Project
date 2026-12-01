# No-show model card

Data: public Medical Appointment No Shows dataset, 109,899 cleaned appointments. Test week 2016-06-01 to 2016-06-08 (26,368 appointments, no-show rate 18.4%).

Operating point: contact the top 25.0% of bookings.

| Model | ROC-AUC | PR-AUC | Precision | Recall | F1 | Brier |
|---|---|---|---|---|---|---|
| Rule: longest wait first | 0.692 | 0.281 | 0.29 | 0.40 | 0.34 | n/a |
| Logistic regression | 0.719 | 0.311 | 0.32 | 0.44 | 0.37 | 0.139 |
| Decision tree | 0.718 | 0.306 | 0.32 | 0.43 | 0.37 | 0.138 |
| Random forest | 0.722 | 0.316 | 0.32 | 0.44 | 0.37 | 0.137 |
| Gradient boosting | 0.726 | 0.327 | 0.33 | 0.45 | 0.38 | 0.137 |

## Calibration (logistic regression)
Before correction: average predicted 21.7% vs actual 18.4%. After intercept shift on the calibration week: 18.4%.

## Fairness (deployed model, test week)

| Group | n | No-show rate | Flag rate | Recall | Precision |
|---|---|---|---|---|---|
| Female | 17,264 | 18.2% | 24.7% | 44.0% | 32.5% |
| Male | 9,104 | 18.7% | 25.6% | 44.0% | 32.2% |
| 0-17 | 6,484 | 20.1% | 38.6% | 61.0% | 31.7% |
| 18-39 | 7,350 | 21.6% | 43.2% | 68.0% | 34.0% |
| 40-64 | 8,931 | 16.2% | 8.7% | 16.2% | 30.0% |
| 65+ | 3,603 | 14.5% | 3.6% | 5.8% | 23.3% |
| No scholarship | 23,813 | 18.1% | 24.4% | 42.6% | 31.6% |
| Scholarship | 2,555 | 20.9% | 30.3% | 55.8% | 38.5% |

Across 33 clinic locations with 300+ test appointments, recall ranged 27.4% to 61.6%.

SMS field excluded by design: AUC 0.719 without it vs 0.720 with it.

Limits: one city, one public system, 2016, six weeks. Must be re-validated on the Network's own data before use.
