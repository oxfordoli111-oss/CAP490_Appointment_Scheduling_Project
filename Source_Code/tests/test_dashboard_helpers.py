import pandas as pd

from dashboard import helpers


def test_kind_labels_distinguish_outputs():
    assert "real" in helpers.kind_label({"kind": "booking_operation"})
    assert "prediction" in helpers.kind_label({"kind": "ml_prediction"})
    assert "Recommendation" in helpers.kind_label({"kind": "management_recommendation"})


def test_availability_matrix():
    m = helpers.availability_matrix([{"clinic": "North", "day": "2026-06-02", "free_bookable": 5},
                                     {"clinic": "East", "day": "2026-06-02", "free_bookable": 2}])
    assert m.loc["North", "2026-06-02"] == 5


def test_gap_messages():
    plan = pd.DataFrame([{"day": "d", "clinic": "North", "clinician_gap": -2}, {"day": "d", "clinic": "East", "clinician_gap": 3},
                         {"day": "d", "clinic": "South", "clinician_gap": 0}])
    msgs = helpers.gap_messages(plan)
    assert len(msgs) == 2 and "short by 2" in msgs[0]
