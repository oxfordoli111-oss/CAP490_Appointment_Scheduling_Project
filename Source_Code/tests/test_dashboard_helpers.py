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


def _contacts():
    item = lambda name, mrn, risk, band, contact, booked, phone="+000-555-0101": {
        "contact": contact, "start_time": "2026-12-10 09:00", "clinic": "North", "clinician": "Dr X", "patient_name": name,
        "mrn": mrn, "phone": phone, "sms_opt_in": 1, "risk": risk, "risk_band": band, "reasons": "", "suggested_action": "",
        "status": "booked", "booked_at": booked}
    return helpers.contact_table({"items": [item("Bikash Gurung", "SYN1", .56, "High", True, "2026-12-07 01:28"),
                                            item("Asha Rai", "SYN2", .20, "Low", False, "2026-11-01 08:00", None),
                                            item("Uma Dahal", "SYN3", .30, "Medium", False, "2026-12-01 10:00")]})


def test_contact_table_shows_phone_or_hidden():
    t = _contacts()
    assert list(t["phone"]) == ["+000-555-0101", "(no phone)", "+000-555-0101"]
    assert set(t["SMS ok"]) == {"yes"}
    hidden = helpers.contact_table({"items": [{**_contacts().iloc[0].to_dict(), "start_time": "2026-12-10 09:00", "risk": .5,
                                               "patient_name": "(hidden)", "risk_band": "High", "suggested_action": "",
                                               "phone": None, "sms_opt_in": 1, "booked_at": ""}]})
    assert hidden["phone"].iloc[0] == "(hidden)"


def test_filter_contacts_search_band_and_sort():
    t = _contacts()
    assert list(helpers.filter_contacts(t, query="gurung")["patient"]) == ["Bikash Gurung"]
    assert list(helpers.filter_contacts(t, query="syn3")["patient"]) == ["Uma Dahal"]
    assert list(helpers.filter_contacts(t, band="Low")["patient"]) == ["Asha Rai"]
    assert list(helpers.filter_contacts(t, only_contact=True)["patient"]) == ["Bikash Gurung"]
    assert list(helpers.filter_contacts(t, sort="Most recently booked")["patient"]) == ["Bikash Gurung", "Uma Dahal", "Asha Rai"]
    assert list(helpers.filter_contacts(t, sort="Patient name (A–Z)")["patient"]) == ["Asha Rai", "Bikash Gurung", "Uma Dahal"]


def test_gap_messages():
    plan = pd.DataFrame([{"day": "d", "clinic": "North", "clinician_gap": -2}, {"day": "d", "clinic": "East", "clinician_gap": 3},
                         {"day": "d", "clinic": "South", "clinician_gap": 0}])
    msgs = helpers.gap_messages(plan)
    assert len(msgs) == 2 and "short by 2" in msgs[0]
