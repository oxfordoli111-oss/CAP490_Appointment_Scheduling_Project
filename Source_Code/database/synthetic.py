"""Synthetic demonstration data for four clinics. No real person is represented.

Patterns (lead time, age, earlier no-shows, weekday) follow the public dataset so the model and
forecasts behave realistically, but every name, phone number and record is invented.
Phone numbers use the reserved fictional range 555-01xx.
"""
from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

import config


CLINICS = [("NOR", "North Clinic", 4), ("CEN", "Central Clinic", 5), ("EAS", "East Clinic", 3), ("SOU", "South Clinic", 3)]
SPECIALTIES = ["General practice", "Paediatrics", "Internal medicine", "Women's health"]
FIRST = ["Asha", "Bikash", "Chandra", "Deepa", "Elena", "Farah", "Gopal", "Hana", "Isha", "Jonas", "Kiran", "Lena",
         "Maya", "Nabin", "Omar", "Priya", "Quinn", "Rohan", "Sita", "Tara", "Uma", "Vikram", "Wen", "Yara", "Zane",
         "Anil", "Bina", "Carlos", "Dina", "Ezra", "Gita", "Hari", "Ines", "Jaya", "Kofi", "Lucia", "Mina", "Nora"]
LAST = ["Adhikari", "Baker", "Chen", "Dahal", "Evans", "Fernandes", "Gurung", "Hamal", "Ito", "Joshi", "Karki", "Lama",
        "Moreno", "Neupane", "Okafor", "Pandey", "Rai", "Shrestha", "Tamang", "Uddin", "Varga", "Wagle", "Yadav", "Zhou"]
# clinician -> clinic code for Mon..Fri (None = not working); several work at two clinics
ROTA = [
    ("Dr A. Sharma", "General practice", ["NOR", "NOR", "CEN", "NOR", "NOR"]),
    ("Dr B. Okoye", "General practice", ["CEN", "CEN", "CEN", "CEN", None]),
    ("Dr C. Rai", "Paediatrics", ["NOR", None, "CEN", "NOR", "CEN"]),
    ("Dr D. Silva", "Internal medicine", ["CEN", "CEN", "EAS", "CEN", "CEN"]),
    ("Dr E. Thapa", "General practice", ["EAS", "EAS", "EAS", "EAS", "EAS"]),
    ("Dr F. Nguyen", "Women's health", ["SOU", "NOR", "SOU", "EAS", "SOU"]),
    ("Dr G. Basnet", "General practice", ["SOU", "SOU", "SOU", None, "SOU"]),
    ("Dr H. Kowalski", "Paediatrics", ["EAS", "SOU", None, "SOU", "EAS"]),
    ("Dr I. Mensah", "General practice", ["NOR", "NOR", "NOR", "NOR", "CEN"]),
    ("Dr J. Pradhan", "Internal medicine", ["CEN", "EAS", "CEN", "CEN", "NOR"]),
    ("Dr K. Haddad", "General practice", [None, "CEN", "NOR", "CEN", "CEN"]),
    ("Dr L. Bista", "Women's health", ["CEN", "CEN", "NOR", None, "NOR"]),
]
SESSIONS = [("09:00", 12), ("14:00", 9)]       # start time, number of 20-minute slots
SLOT_MINUTES = 20
# relative demand by weekday (Mon..Fri) and by clinic, from the public data's weekday pattern
WEEKDAY_DEMAND = [1.00, 1.02, 0.97, 0.93, 0.86]
CLINIC_FILL = {"NOR": 0.86, "CEN": 0.90, "EAS": 0.78, "SOU": 0.72}


def _lead_days(rng: random.Random) -> int:
    u = rng.random()
    if u < 0.30:
        return 0
    if u < 0.42:
        return rng.randint(1, 3)
    if u < 0.70:
        return rng.randint(4, 14)
    if u < 0.90:
        return rng.randint(15, 35)
    return rng.randint(36, 70)


def _birth_date(rng: random.Random, today: date) -> date:
    u = rng.random()
    age = rng.randint(0, 17) if u < 0.25 else rng.randint(18, 39) if u < 0.53 else rng.randint(40, 64) if u < 0.86 else rng.randint(65, 95)
    return today - timedelta(days=int(age * 365.25 + rng.randint(0, 364)))


def generate(conn, model, today: date | None = None, weeks_back: int = 16, weeks_ahead: int = 3,
             n_patients: int = 2400, seed: int = 42) -> dict:
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)
    today = today or config.today()
    now = datetime.combine(today, datetime.min.time()).replace(hour=8)
    stamp = now.strftime("%Y-%m-%d %H:%M")

    conn.executemany("INSERT INTO clinics (code, name, rooms) VALUES (?,?,?)", CLINICS)
    code_to_id = {r[0]: r[1] for r in conn.execute("SELECT code, clinic_id FROM clinics")}
    conn.executemany("INSERT INTO clinicians (full_name, specialty) VALUES (?,?)", [(n, s) for n, s, _ in ROTA])

    patients = []
    for i in range(1, n_patients + 1):
        bd = _birth_date(rng, today)
        age = (today - bd).days / 365.25
        patients.append((f"SYN{i:06d}", rng.choice(FIRST), rng.choice(LAST), bd.isoformat(),
                         "F" if rng.random() < 0.65 else "M", f"+000-555-01{i % 100:02d}-{i:04d}",
                         1 if rng.random() < 0.9 else 0,
                         int(rng.random() < (0.02 + 0.006 * max(age - 30, 0))),
                         int(rng.random() < (0.01 + 0.002 * max(age - 30, 0))),
                         int(rng.random() < 0.03), int(rng.random() < 0.02), stamp))
    conn.executemany("""INSERT INTO patients (mrn, first_name, last_name, birth_date, gender, phone, sms_opt_in,
                        hypertension, diabetes, alcoholism, handicap, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", patients)
    pat = pd.DataFrame(patients, columns=["mrn", "first", "last", "birth_date", "gender", "phone", "sms", "hypertension",
                                          "diabetes", "alcoholism", "handicap", "created"])
    pat["patient_id"] = range(1, n_patients + 1)
    frequent = np_rng.gamma(0.6, 1.0, n_patients)          # some patients book much more often
    frequent = frequent / frequent.sum()
    reliability = np_rng.normal(0, 0.6, n_patients)          # personal tendency to miss visits

    # slots
    first_day = today - timedelta(weeks=weeks_back)
    first_day -= timedelta(days=first_day.weekday())
    last_day = today + timedelta(weeks=weeks_ahead)
    slot_rows = []
    d = first_day
    while d <= last_day:
        if d.weekday() < 5:
            for cid, (_, _, rota) in enumerate(ROTA, start=1):
                code = rota[d.weekday()]
                if code is None:
                    continue
                for start, count in SESSIONS:
                    t = datetime.combine(d, datetime.strptime(start, "%H:%M").time())
                    for k in range(count):
                        s = t + timedelta(minutes=SLOT_MINUTES * k)
                        slot_rows.append((code_to_id[code], cid, s.strftime("%Y-%m-%d %H:%M"),
                                          (s + timedelta(minutes=SLOT_MINUTES)).strftime("%Y-%m-%d %H:%M"), code))
        d += timedelta(days=1)
    conn.executemany("INSERT INTO slots (clinic_id, clinician_id, start_time, end_time) VALUES (?,?,?,?)",
                     [r[:4] for r in slot_rows])
    slots = pd.DataFrame(slot_rows, columns=["clinic_id", "clinician_id", "start_time", "end_time", "code"])
    slots["slot_id"] = range(1, len(slots) + 1)
    slots["start"] = pd.to_datetime(slots.start_time)

    # bookings: fill each slot with a probability set by clinic, weekday and a mild upward trend
    appts, busy = [], {}
    total_days = (last_day - first_day).days or 1
    for s in slots.itertuples():
        day_index = (s.start.date() - first_day).days
        p_fill = CLINIC_FILL[s.code] * WEEKDAY_DEMAND[s.start.weekday()] * (0.95 + 0.08 * day_index / total_days)
        lead = _lead_days(rng)
        booked_at = s.start.normalize() - timedelta(days=lead) + timedelta(hours=8 + rng.randint(0, 8), minutes=rng.randint(0, 59))
        if lead == 0:
            booked_at = s.start - timedelta(minutes=rng.randint(30, 180))
        if booked_at >= now:                       # booking not made yet (future slot, booked later)
            continue
        if s.start > now:                          # future slots fill up over time
            p_fill *= max(0.25, 1 - (s.start - now).days / 30)
        if rng.random() > min(p_fill, 0.98):
            continue
        for _ in range(5):                         # pick a patient free at that time
            pid = int(np_rng.choice(n_patients, p=frequent)) + 1
            if (pid, s.start.date()) not in busy:
                break
        else:
            continue
        busy[(pid, s.start.date())] = True
        appts.append([s.slot_id, pid, s.clinic_id, booked_at, s.start, lead])

    a = pd.DataFrame(appts, columns=["slot_id", "patient_id", "clinic_id", "booked_at", "start", "lead_days"])
    a = a.merge(pat[["patient_id", "birth_date", "gender", "hypertension", "diabetes", "alcoholism", "handicap"]], on="patient_id")
    a["age"] = ((a.start - pd.to_datetime(a.birth_date)).dt.days // 365.25).clip(lower=0)
    a["weekday"] = a.start.dt.day_name()
    a = a.sort_values("start").reset_index(drop=True)
    past = (a.start < now).to_numpy()

    # Outcomes for past visits, in time order so each patient's history only uses earlier visits.
    # Risk = the model's own formula (base features + this patient's real history) + a personal
    # tendency term, shifted so the overall rate stays near the public data's ~20%.
    a["prior_visits"], a["prior_noshows"] = 0, 0
    base_logit = np.log(model.predict(a) / (1 - model.predict(a)))
    w = dict(zip(model.spec["features"], model.weights))
    personal = reliability[a.patient_id.values - 1] - 0.35
    history: dict[int, list[int]] = {}
    outcomes = []
    for i, row in enumerate(a.itertuples()):
        h = history.setdefault(row.patient_id, [])
        if rng.random() < 0.05:
            outcomes.append("cancelled"); continue
        if not past[i]:
            outcomes.append("booked" if rng.random() > 0.15 else "confirmed"); continue
        v, n = len(h), sum(h)
        z = (base_logit[i] + personal[i] + w["prior_visits"] * math.log1p(min(v, 20))
             + w["prior_noshows"] * math.log1p(min(n, 20)) - (w["no_history"] if v > 0 else 0.0))
        ns = rng.random() < 1 / (1 + math.exp(-z))
        outcomes.append("no_show" if ns else "attended")
        h.append(int(ns))
    a["status"] = outcomes
    conn.executemany("""INSERT INTO appointments (slot_id, patient_id, clinic_id, status, booked_at, booked_by, cancelled_at, cancel_reason)
                        VALUES (?,?,?,?,?,NULL,?,?)""",
                     [(int(r.slot_id), int(r.patient_id), int(r.clinic_id), r.status, r.booked_at.strftime("%Y-%m-%d %H:%M"),
                       (r.booked_at + timedelta(days=0.5)).strftime("%Y-%m-%d %H:%M") if r.status == "cancelled" else None,
                       "Patient request (synthetic)" if r.status == "cancelled" else None) for r in a.itertuples()])
    return {"clinics": len(CLINICS), "clinicians": len(ROTA), "patients": n_patients, "slots": len(slots),
            "appointments": len(a), "past_no_show_rate": float((a.status == "no_show").sum() / a.status.isin(["no_show", "attended"]).sum()),
            "today": today.isoformat()}
