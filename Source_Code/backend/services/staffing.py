"""Staff and resource plan: a MANAGEMENT RECOMMENDATION built from bookings, risk scores and
forecasts. Every number comes from a formula a manager can check by hand; all inputs editable."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from backend.security import clinic_scope, require
from backend.services.errors import ValidationFailed
from database.db import rows


@dataclass
class PlanAssumptions:
    visit_minutes: float = 20          # length of one visit
    clinician_hours: float = 6         # patient-facing hours per clinician per day
    visits_per_room: float = 21        # visits one consulting room can host per day
    contact_share: float = 0.25        # share of bookings staff contact
    contact_minutes: float = 5         # minutes per reminder call or message follow-up
    outreach_hours: float = 4          # contact hours per outreach staff member per day
    fallback_no_show_rate: float = 0.18  # used for forecast bookings not yet made (no score yet)

    def validate(self) -> None:
        for k, v in asdict(self).items():
            if v is None or v < 0 or (k != "fallback_no_show_rate" and v == 0):
                raise ValidationFailed(f"{k} must be a positive number")
        if not 0 < self.contact_share <= 1 or not 0 <= self.fallback_no_show_rate < 1:
            raise ValidationFailed("contact_share must be in (0, 1] and fallback_no_show_rate in [0, 1)")


def plan_for_day(bookings: float, expected_no_shows: float, contacts_no_shows: float,
                 scheduled_clinicians: int, rooms: int, a: PlanAssumptions) -> dict:
    """Pure arithmetic (unit-tested): expected visits -> clinicians, rooms, outreach staff."""
    expected_visits = max(bookings - expected_no_shows, 0)
    clinicians = math.ceil(expected_visits * a.visit_minutes / 60 / a.clinician_hours) if expected_visits else 0
    rooms_needed = math.ceil(expected_visits / a.visits_per_room) if expected_visits else 0
    contacts = math.ceil(bookings * a.contact_share) if bookings else 0
    outreach = math.ceil(contacts * a.contact_minutes / 60 / a.outreach_hours) if contacts else 0
    return {"bookings": round(bookings, 1), "expected_no_shows": round(expected_no_shows, 1),
            "expected_visits": round(expected_visits, 1), "clinicians_needed": clinicians,
            "clinicians_scheduled": scheduled_clinicians, "clinician_gap": scheduled_clinicians - clinicians,
            "rooms_needed": rooms_needed, "rooms_available": rooms, "contacts": contacts, "outreach_staff": outreach,
            "waiting_list_offers": round(contacts_no_shows)}


def staff_plan(conn, user: dict, start_day: str, days: int = 5, assumptions: PlanAssumptions | None = None) -> dict:
    require(user, "view_staff_plan")
    a = assumptions or PlanAssumptions()
    a.validate()
    try:
        start = datetime.strptime(start_day, "%Y-%m-%d")
    except ValueError:
        raise ValidationFailed("start_day must be YYYY-MM-DD")
    if not 1 <= days <= 21:
        raise ValidationFailed("days must be 1-21")
    scope = clinic_scope(user)
    clinics = [c for c in rows(conn, "SELECT clinic_id, name, rooms FROM clinics") if scope is None or c["clinic_id"] in scope]
    forecast = {(f["clinic_id"], f["forecast_date"]): f["predicted"] for f in rows(conn,
                "SELECT clinic_id, forecast_date, predicted FROM forecasts WHERE created_at = (SELECT MAX(created_at) FROM forecasts)")}
    out = []
    for i in range(days):
        day = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        for c in clinics:
            booked = rows(conn, """SELECT COALESCE(pr.risk, ?) AS risk FROM appointments a JOIN slots s USING (slot_id)
                                   LEFT JOIN predictions pr ON pr.prediction_id = (SELECT MAX(prediction_id) FROM predictions WHERE appointment_id = a.appointment_id)
                                   WHERE a.clinic_id = ? AND a.status IN ('booked','confirmed','attended','no_show')
                                     AND date(s.start_time) = ? ORDER BY risk DESC""", (a.fallback_no_show_rate, c["clinic_id"], day))
            sched = rows(conn, "SELECT COUNT(DISTINCT clinician_id) AS n FROM slots WHERE clinic_id = ? AND date(start_time) = ?",
                         (c["clinic_id"], day))[0]["n"]
            if not sched and not booked:
                continue                                    # clinic closed that day
            risks = [b["risk"] for b in booked]
            fc = forecast.get((c["clinic_id"], day))
            extra = max((fc or 0) - len(risks), 0)          # bookings still expected to be made
            bookings = len(risks) + extra
            expected_ns = sum(risks) + extra * a.fallback_no_show_rate
            k = math.ceil(len(risks) * a.contact_share)
            row = plan_for_day(bookings, expected_ns, sum(risks[:k]), sched, c["rooms"], a)
            out.append({"day": day, "clinic": c["name"], "clinic_id": c["clinic_id"], "already_booked": len(risks),
                        "forecast_bookings": None if fc is None else round(fc, 1), **row})
    return {"kind": "management_recommendation", "assumptions": asdict(a),
            "note": "Recommendation for managers to review. Uses calibrated risk scores and the latest forecast.",
            "items": out}
