"""Pure data-shaping helpers for the dashboard (unit-tested without Streamlit)."""
from __future__ import annotations

import pandas as pd

KIND_LABEL = {
    "booking_operation": "Booking record (real data)",
    "ml_prediction": "Machine learning prediction (estimate, may be wrong)",
    "management_recommendation": "Recommendation for managers (staff decide)",
    "report": "Report",
}


def kind_label(payload: dict) -> str:
    return KIND_LABEL.get(payload.get("kind", ""), "")


def availability_matrix(items: list[dict]) -> pd.DataFrame:
    """Rows = clinic, columns = day, values = free bookable slots."""
    if not items:
        return pd.DataFrame()
    df = pd.DataFrame(items)
    return df.pivot_table(index="clinic", columns="day", values="free_bookable", aggfunc="sum", fill_value=0)


def contact_table(payload: dict) -> pd.DataFrame:
    df = pd.DataFrame(payload.get("items", []))
    if df.empty:
        return df
    df["time"] = df["start_time"].str[11:]
    df["risk %"] = (df["risk"] * 100).round(0).astype(int)
    cols = ["contact", "time", "clinic", "clinician", "patient_name", "risk %", "risk_band", "reasons", "suggested_action", "status"]
    return df[cols].rename(columns={"patient_name": "patient", "risk_band": "band", "suggested_action": "suggested action"})


def forecast_frame(payload: dict) -> pd.DataFrame:
    df = pd.DataFrame(payload.get("items", []))
    if df.empty:
        return df
    df["forecast_date"] = pd.to_datetime(df["forecast_date"])
    return df.pivot_table(index="forecast_date", columns="clinic", values="predicted")


def plan_frame(payload: dict) -> pd.DataFrame:
    df = pd.DataFrame(payload.get("items", []))
    if df.empty:
        return df
    keep = ["day", "clinic", "already_booked", "forecast_bookings", "expected_no_shows", "expected_visits",
            "clinicians_needed", "clinicians_scheduled", "clinician_gap", "rooms_needed", "rooms_available",
            "contacts", "outreach_staff", "waiting_list_offers"]
    return df[keep]


def gap_messages(plan: pd.DataFrame) -> list[str]:
    """Plain-language staffing alerts: where scheduled clinicians differ from the need."""
    msgs = []
    for r in plan.itertuples():
        if r.clinician_gap < 0:
            msgs.append(f"{r.day} {r.clinic}: short by {-r.clinician_gap} clinician(s) for the expected visits.")
        elif r.clinician_gap >= 2:
            msgs.append(f"{r.day} {r.clinic}: {r.clinician_gap} more clinician(s) scheduled than needed; consider moving a session.")
    return msgs
