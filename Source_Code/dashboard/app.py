"""Administrative dashboard (Streamlit). Start the API first, then from Source_Code:
    streamlit run dashboard/app.py
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # allow "import config" etc.

import config
import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.api_client import Api, ApiError
from dashboard.helpers import (CONTACT_SORTS, availability_matrix, contact_table, filter_contacts, forecast_frame,
                               gap_messages, kind_label, plan_frame)

st.set_page_config(page_title="Scheduling Dashboard", layout="wide")


def next_weekday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def badge(payload: dict) -> None:
    label = kind_label(payload)
    if label:
        st.caption(f"Output type: **{label}**")


# ---------------------------------------------------------------- sign in
if "api" not in st.session_state:
    st.title("Multi-Clinic Scheduling Dashboard")
    st.caption("CAP 490 prototype · synthetic data only · predictions are advisory")
    with st.form("login"):
        username = st.text_input("Username", value="network.manager")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            api = Api()
            try:
                st.session_state.user = api.login(username, password)
                st.session_state.api = api
                st.rerun()
            except ApiError as e:
                st.error(str(e))
    st.stop()

api: Api = st.session_state.api
user = st.session_state.user
st.sidebar.write(f"**{user['full_name']}**  \n{user['role'].replace('_', ' ')}")
if st.sidebar.button("Sign out"):
    st.session_state.clear(); st.rerun()

try:
    clinics = api.get("/clinics")
except ApiError as e:
    st.error(str(e)); st.stop()
names = {c["clinic_id"]: c["name"] for c in clinics}
choice = st.sidebar.selectbox("Clinic", ["All permitted clinics"] + [names[i] for i in names])
clinic_id = None if choice.startswith("All") else next(i for i, n in names.items() if n == choice)
today = config.today()   # clinic clock (Nepal time), the same "today" the booking page uses
day = st.sidebar.date_input("Day", next_weekday(today + timedelta(days=1)))
st.sidebar.markdown(f"**{day:%a, %d %b %Y}**")
st.sidebar.caption(f"Clinic time zone: {config.TIMEZONE}")
if st.sidebar.button("↻ Refresh data"):
    st.rerun()   # every tab asks the API again, so new bookings from the booking page appear

tabs = st.tabs(["Availability", "Contact list", "Forecast", "Staff plan", "Reports", "Model", "Audit"])


def guarded(fn):
    try:
        fn()
    except ApiError as e:
        st.warning(str(e))


# ---------------------------------------------------------------- 1. availability (booking record)
def tab_availability():
    data = api.get("/availability/summary", start_day=str(day), days=7)
    badge(data)
    st.subheader("Free bookable slots by clinic and day")
    m = availability_matrix(data["items"])
    if m.empty:   # a plain if, not "a if c else b": Streamlit "magic" would print the returned object
        st.info("No slots in this period.")
    else:
        st.dataframe(m, width="stretch")
    detail = api.get("/availability", day=str(day), clinic_id=clinic_id)
    st.subheader(f"Free slots on {day}")
    st.dataframe(pd.DataFrame(detail["items"])[["clinic", "clinician", "specialty", "start_time"]] if detail["items"] else pd.DataFrame(),
                 width="stretch", hide_index=True)


# ---------------------------------------------------------------- 2. contact list (ML prediction + recommendation)
def tab_contacts():
    share = st.slider("Share of bookings staff can contact", 0.05, 1.0, 0.25, 0.05)
    data = api.get("/predictions/contact-list", day=str(day), clinic_id=clinic_id, share=share)
    badge(data)
    st.info(data["note"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Bookings", data["count"]); c2.metric("To contact", data["flagged"]); c3.metric("Expected no-shows", data["expected_no_shows"])

    f = st.columns([3, 2, 1.3, 1.3])
    query = f[0].text_input("Search patient, MRN, phone or clinician", placeholder="e.g. Gurung or SYN002090")
    sort = f[1].selectbox("Sort by", list(CONTACT_SORTS))
    band = f[2].selectbox("Risk band", ["All", "High", "Medium", "Low"])
    f[3].write(""); only = f[3].checkbox("Only 'to contact'")
    table = contact_table(data)
    shown = filter_contacts(table, query, band, only, sort)
    if len(shown) != len(table):
        st.caption(f"Showing {len(shown)} of {len(table)} bookings.")
    st.dataframe(shown, width="stretch", hide_index=True)
    st.caption("Phone numbers are synthetic (+000-555-01xx) except for patients you registered yourself. "
               "'SMS ok' = the patient agreed to text reminders. Analysts and network managers see '(hidden)'.")


# ---------------------------------------------------------------- 3. forecast (ML prediction)
def tab_forecast():
    data = api.get("/forecast", clinic_id=clinic_id)
    badge(data)
    st.caption(data["note"])
    f = forecast_frame(data)
    if f.empty:
        st.info("No forecast yet. A data analyst or admin can run one below.")
    else:
        st.plotly_chart(px.line(f, markers=True, labels={"value": "Booked appointments", "forecast_date": "Date"}),
                        width="stretch")
        st.dataframe(f.round(1), width="stretch")
    with st.expander("Accuracy check (last 10 business days held back)"):
        acc = api.get("/forecast/accuracy", test_days=10)
        st.dataframe(pd.DataFrame(acc["items"]), width="stretch", hide_index=True)
    if user["role"] in ("data_analyst", "admin") and st.button("Re-run forecast now"):
        st.success(api.post("/forecast/run")); st.rerun()


# ---------------------------------------------------------------- 4. staff plan (management recommendation)
def tab_plan():
    with st.form("plan"):
        c = st.columns(4)
        a = {"visit_minutes": c[0].number_input("Visit minutes", 5.0, 120.0, 20.0),
             "clinician_hours": c[1].number_input("Clinician hours/day", 1.0, 12.0, 6.0),
             "visits_per_room": c[2].number_input("Visits per room/day", 1.0, 60.0, 21.0),
             "contact_share": c[3].number_input("Contact share", 0.05, 1.0, 0.25),
             "contact_minutes": c[0].number_input("Minutes per contact", 1.0, 30.0, 5.0),
             "outreach_hours": c[1].number_input("Outreach hours/person", 1.0, 12.0, 4.0)}
        days = c[2].number_input("Days", 1, 21, 5)
        st.form_submit_button("Build plan")
    data = api.post("/staff-plan", {"start_day": str(day), "days": int(days), **a})
    badge(data)
    st.caption(data["note"])
    plan = plan_frame(data)
    if clinic_id is not None and not plan.empty:
        plan = plan[plan.clinic == names[clinic_id]]
    for msg in gap_messages(plan):
        st.warning(msg)
    st.dataframe(plan, width="stretch", hide_index=True)
    st.caption("Clinicians needed = expected visits × visit minutes ÷ 60 ÷ clinician hours (rounded up). "
               "Expected visits = bookings − sum of calibrated risk scores.")


# ---------------------------------------------------------------- 5. reports
def tab_reports():
    start = st.date_input("From", today - timedelta(days=28), key="r_from")
    end = st.date_input("To", today - timedelta(days=1), key="r_to")
    data = api.get("/reports/clinic-summary", start_day=str(start), end_day=str(end))
    df = pd.DataFrame(data["items"])
    st.dataframe(df, width="stretch", hide_index=True)
    if not df.empty:
        st.plotly_chart(px.bar(df, x="clinic", y="no_show_rate", title="No-show rate by clinic"), width="stretch")


# ---------------------------------------------------------------- 6. model card and monitoring
def tab_model():
    st.markdown(api.get("/model/card")["markdown"])
    mon = api.get("/reports/model-monitoring", start_day=str(today - timedelta(days=28)), end_day=str(today - timedelta(days=1)))
    st.subheader("Live check: predicted vs actual no-show rate (last 4 weeks)")
    st.dataframe(pd.DataFrame(mon["items"]).round(3), width="stretch", hide_index=True)
    st.caption(mon["note"])


def tab_audit():
    st.dataframe(pd.DataFrame(api.get("/audit", limit=200)), width="stretch", hide_index=True)


for tab, fn in zip(tabs, [tab_availability, tab_contacts, tab_forecast, tab_plan, tab_reports, tab_model, tab_audit]):
    with tab:
        guarded(fn)
