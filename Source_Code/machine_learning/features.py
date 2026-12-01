"""Model features shared by training (public data) and scoring (booking database).

Only information known when the appointment is booked is used. Deliberately excluded:
  * SMS reminder sent  - it is the action the model helps decide, so using it as an input
                         would create a feedback loop (and same-day bookings never get one).
  * welfare scholarship - socioeconomic proxy, excluded for fairness (still audited).
  * clinic location     - used for demand forecasting by clinic, not for patient risk.
Patient history counts must come only from visits that finished BEFORE this appointment.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

AGE_BANDS = [("age_0_17", 0, 17), ("age_18_39", 18, 39), ("age_40_64", 40, 64), ("age_65_plus", 65, 200)]
LEAD_BANDS = [("lead_same_day", 0, 0), ("lead_1_2", 1, 2), ("lead_3_7", 3, 7),
              ("lead_8_14", 8, 14), ("lead_15_30", 15, 30), ("lead_31_plus", 31, 10_000)]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
BINARY = ["female", "hypertension", "diabetes", "alcoholism", "handicap_any"]
HISTORY = ["prior_visits", "prior_noshows", "no_history"]

# Age 18-39, booked 3-7 days ahead and Wednesday are the reference groups (left out of the
# one-hot columns), so every coefficient reads as "compared with that typical booking".
FEATURE_NAMES = (
    [n for n, _, _ in AGE_BANDS if n != "age_18_39"]
    + [n for n, _, _ in LEAD_BANDS if n != "lead_3_7"]
    + ["wd_" + d.lower() for d in WEEKDAYS if d != "Wednesday"]
    + BINARY + HISTORY
)

REQUIRED_COLUMNS = ["age", "gender", "lead_days", "weekday"]

PLAIN_REASON = {
    "lead_same_day": "Booked for the same day",
    "lead_1_2": "Booked 1-2 days ahead",
    "lead_8_14": "Booked 8-14 days ahead",
    "lead_15_30": "Booked 15-30 days ahead",
    "lead_31_plus": "Booked more than 30 days ahead",
    "age_0_17": "Patient aged 0-17",
    "age_40_64": "Patient aged 40-64",
    "age_65_plus": "Patient aged 65 or over",
    "prior_noshows": "Has missed earlier appointments",
    "prior_visits": "Number of earlier visits",
    "no_history": "No earlier visits on record",
    "female": "Gender",
    "hypertension": "Hypertension recorded",
    "diabetes": "Diabetes recorded",
    "alcoholism": "Alcohol-use condition recorded",
    "handicap_any": "Disability recorded",
}
for _d in WEEKDAYS:
    PLAIN_REASON["wd_" + _d.lower()] = f"Appointment on a {_d}"


def _band(values: pd.Series, bands) -> pd.DataFrame:
    out = {}
    for name, lo, hi in bands:
        out[name] = ((values >= lo) & (values <= hi)).astype(float)
    return pd.DataFrame(out, index=values.index)


def build_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Turn booking records into the numeric matrix the model expects (columns = FEATURE_NAMES).

    Required columns: age, gender (F/M), lead_days (>= 0), weekday (e.g. 'Monday').
    Optional (default 0): hypertension, diabetes, alcoholism, handicap, prior_visits, prior_noshows.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")
    age = pd.to_numeric(df["age"], errors="raise").clip(0, 110)
    lead = pd.to_numeric(df["lead_days"], errors="raise")
    if (lead < 0).any():
        raise ValueError("lead_days cannot be negative (visit before booking)")
    get = lambda c: pd.to_numeric(df[c], errors="coerce").fillna(0) if c in df.columns else pd.Series(0.0, index=df.index)
    m = pd.concat([_band(age, AGE_BANDS), _band(lead, LEAD_BANDS)], axis=1)
    wd = df["weekday"].astype(str).str.capitalize()
    for d in WEEKDAYS:
        m["wd_" + d.lower()] = (wd == d).astype(float)
    m["female"] = (df["gender"].astype(str).str.upper().str[0] == "F").astype(float)
    for c in ["hypertension", "diabetes", "alcoholism"]:
        m[c] = (get(c) > 0).astype(float)
    m["handicap_any"] = (get("handicap") > 0).astype(float)
    visits = get("prior_visits") if "prior_visits" in df.columns else get("prior_appts")
    m["prior_visits"] = np.log1p(visits.clip(0, 20))
    m["prior_noshows"] = np.log1p(get("prior_noshows").clip(0, 20))
    m["no_history"] = (visits <= 0).astype(float)
    return m[FEATURE_NAMES].astype(float)


def age_band_label(age: float) -> str:
    for (_, lo, hi), label in zip(AGE_BANDS, ["0-17", "18-39", "40-64", "65+"], strict=True):
        if lo <= age <= hi:
            return label
    return "65+"
