import json

import numpy as np
import pandas as pd
import pytest

import config
from backend.services import predictions
from database import db
from machine_learning.features import FEATURE_NAMES, build_matrix
from machine_learning.metrics import flag_top, operating_point
from machine_learning.scorer import NoShowModel, get_model
from tests.conftest import NOW


def test_feature_matrix_shape_and_validation():
    df = pd.DataFrame({"age": [5, 70], "gender": ["F", "M"], "lead_days": [0, 40], "weekday": ["Monday", "Friday"]})
    m = build_matrix(df)
    assert list(m.columns) == FEATURE_NAMES and m.loc[0, "lead_same_day"] == 1 and m.loc[1, "lead_31_plus"] == 1
    assert m.loc[0, "no_history"] == 1
    with pytest.raises(ValueError):
        build_matrix(df.assign(lead_days=[-1, 0]))
    with pytest.raises(ValueError):
        build_matrix(df.drop(columns=["age"]))


def test_saved_model_loads_and_is_calibrated_style():
    spec = json.loads(config.MODEL_PATH.read_text())
    assert spec["features"] == FEATURE_NAMES
    m = get_model(str(config.MODEL_PATH))
    df = pd.DataFrame({"age": [30, 30], "gender": ["F", "F"], "lead_days": [0, 45], "weekday": ["Tuesday", "Tuesday"]})
    risk = m.predict(df)
    assert 0 < risk[0] < risk[1] < 1                          # booking further ahead -> higher risk
    out = m.score(df)
    assert set(out.risk_band) <= {"Low", "Medium", "High"}
    assert "Booked more than 30 days ahead" in out.reasons.iloc[1]
    assert "Gender" not in " ".join(out.reasons)


def test_wrong_model_file_rejected(tmp_path):
    spec = json.loads(config.MODEL_PATH.read_text())
    spec["features"] = spec["features"][:-1]
    with pytest.raises(ValueError):
        NoShowModel(spec)


def test_operating_point_counts():
    y = np.array([1, 0, 1, 0, 0, 0, 0, 1])
    s = np.array([.9, .8, .7, .1, .2, .3, .05, .6])
    op = operating_point(y, s, 0.25)
    assert op["confusion"] == {"tp": 1, "fp": 1, "fn": 2, "tn": 4}
    assert flag_top(s, 0.5).sum() == 4


def test_history_features_use_only_earlier_finished_visits(conn):
    a = db.one(conn, """SELECT a.appointment_id, a.patient_id, s.start_time FROM appointments a JOIN slots s USING (slot_id)
                        WHERE a.status = 'booked' AND s.start_time > ? ORDER BY s.start_time LIMIT 1""", (NOW,))
    f = predictions.feature_frame(conn, [a["appointment_id"]], NOW).iloc[0]
    expected = db.one(conn, """SELECT COUNT(*) AS n FROM appointments x JOIN slots y USING (slot_id)
                               WHERE x.patient_id = ? AND x.status IN ('attended','no_show') AND y.start_time < ?""",
                      (a["patient_id"], NOW))["n"]
    assert f.prior_visits == expected


def test_scoring_never_changes_bookings(conn, users):
    before = db.rows(conn, "SELECT appointment_id, status FROM appointments ORDER BY appointment_id")
    r = predictions.score_upcoming(conn, users["analyst"], days=7, now=NOW)
    assert r["kind"] == "ml_prediction" and r["scored"] > 0
    assert db.rows(conn, "SELECT appointment_id, status FROM appointments ORDER BY appointment_id") == before


def test_contact_list_flags_top_share_and_hides_names_for_analyst(conn, users):
    day = db.one(conn, """SELECT date(s.start_time) AS d FROM appointments a JOIN slots s USING (slot_id)
                          WHERE s.start_time > ? AND a.status IN ('booked','confirmed') LIMIT 1""", (NOW,))["d"]
    cl = predictions.contact_list(conn, users["north.manager"], day, share=0.25)
    assert cl["flagged"] == -(-cl["count"] // 4)
    risks = [i["risk"] for i in cl["items"]]
    assert risks == sorted(risks, reverse=True)
    assert all(i["clinic_id"] in users["north.manager"]["clinic_ids"] for i in cl["items"])
    an = predictions.contact_list(conn, users["analyst"], day)
    assert all(i["patient_name"] == "(hidden)" and i["phone"] is None for i in an["items"])
