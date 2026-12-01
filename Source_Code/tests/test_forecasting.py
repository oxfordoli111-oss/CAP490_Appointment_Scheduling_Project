import numpy as np
import pandas as pd
import pytest

from backend.services import forecasting_service, reports, staffing
from backend.services.errors import ValidationFailed
from forecasting import methods
from tests.conftest import TODAY


def weekly_series(weeks=6, noise=0.0, seed=0):
    idx = pd.bdate_range("2026-01-05", periods=5 * weeks)
    pattern = np.array([100, 102, 97, 93, 86])
    rng = np.random.default_rng(seed)
    return pd.Series(pattern[idx.dayofweek] + rng.normal(0, noise, len(idx)), index=idx)


@pytest.mark.parametrize("name", list(methods.METHODS))
def test_methods_recover_a_clean_weekly_pattern(name):
    s = weekly_series()
    fc = methods.forecast(s, horizon=5, method=name)
    assert list(fc.index.dayofweek) == [0, 1, 2, 3, 4]
    assert np.allclose(fc.values, [100, 102, 97, 93, 86], atol=3)


def test_error_metrics():
    a = pd.Series([100.0, 200.0], index=pd.bdate_range("2026-01-05", periods=2))
    p = pd.Series([110.0, 180.0], index=a.index)
    e = methods.errors(a, p)
    assert e["mae"] == 15 and round(e["rmse"], 3) == round(np.sqrt((100 + 400) / 2), 3)
    assert e["wape"] == 30 / 300 and e["mape"] == pytest.approx((0.1 + 0.1) / 2)


def test_sarima_refuses_short_history():
    with pytest.raises(ValueError, match="at least"):
        methods.sarima(weekly_series(6), pd.bdate_range("2026-03-02", periods=5))


def test_plan_arithmetic_matches_hand_calculation():
    a = staffing.PlanAssumptions(visit_minutes=20, clinician_hours=6, visits_per_room=24, contact_share=0.25,
                                 contact_minutes=5, outreach_hours=4)
    r = staffing.plan_for_day(bookings=4302, expected_no_shows=865, contacts_no_shows=355,
                              scheduled_clinicians=180, rooms=150, a=a)
    assert r["expected_visits"] == 3437
    assert r["clinicians_needed"] == 191            # 3437 x 20 / 60 / 6 = 190.9 -> 191
    assert r["rooms_needed"] == 144                 # 3437 / 24 = 143.2 -> 144
    assert r["contacts"] == 1076 and r["outreach_staff"] == 23
    assert r["clinician_gap"] == -11


def test_invalid_assumptions_rejected():
    with pytest.raises(ValidationFailed):
        staffing.PlanAssumptions(visit_minutes=0).validate()


def test_staff_plan_from_database(conn, users):
    plan = staffing.staff_plan(conn, users["network.manager"], "2026-06-02", 3)
    assert plan["kind"] == "management_recommendation" and len(plan["items"]) == 12   # 4 clinics x 3 days
    for r in plan["items"]:
        assert r["expected_visits"] <= r["bookings"] and r["clinicians_needed"] >= 0
    own = staffing.staff_plan(conn, users["north.manager"], "2026-06-02", 3)
    assert {r["clinic_id"] for r in own["items"]} == users["north.manager"]["clinic_ids"]


def test_forecast_service_and_accuracy(conn, users):
    r = forecasting_service.run_forecasts(conn, users["analyst"], horizon=5, today=TODAY.isoformat())
    assert r["rows"] == 20
    latest = forecasting_service.latest_forecast(conn, users["north.manager"])
    assert {i["clinic_id"] for i in latest["items"]} == users["north.manager"]["clinic_ids"]
    acc = forecasting_service.accuracy_check(conn, users["analyst"], test_days=5, today=TODAY.isoformat())
    assert acc["items"] and all(i["wape"] is not None for i in acc["items"])


def test_reports(conn, users):
    s = reports.clinic_summary(conn, users["network.manager"], "2026-05-01", "2026-05-29")
    assert len(s["items"]) == 4 and all(0 <= i["no_show_rate"] <= 1 for i in s["items"])
    m = reports.model_monitoring(conn, users["analyst"], "2026-05-04", "2026-05-29")
    assert m["n"] > 0 and {i["band"] for i in m["items"]} <= {"Low", "Medium", "High"}
