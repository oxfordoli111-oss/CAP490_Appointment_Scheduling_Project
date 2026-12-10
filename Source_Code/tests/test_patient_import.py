"""Uploading many patients from one Excel file."""
import io
from datetime import datetime

import pytest
from openpyxl import Workbook, load_workbook

from backend.services import patient_import
from backend.services.errors import Forbidden, ValidationFailed
from database import db

HEAD = ["First name", "Surname", "Date of birth", "Gender", "Phone", "sms_opt_in", "handicap"]


def xlsx(*lines, head=HEAD):
    wb = Workbook()
    for line in (head, *lines):
        wb.active.append(line)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def count(conn, table="patients"):
    return db.one(conn, f"SELECT COUNT(*) AS n FROM {table}")["n"]


GOOD = ["asha", "Testperson", datetime(1990, 4, 15), "Female", 5550001111, "No", None]


def test_check_saves_nothing_then_import_registers(conn, users):
    f = xlsx(GOOD, ["Ravi", "Sampleton", "1985-01-30", "m", "+000-555-9999", "Yes", 2])
    before, log = count(conn), count(conn, "audit_log")
    r = patient_import.import_patients(conn, users["north.reception"], f, check_only=True)
    assert r["accepted"] == 2 and {x["status"] for x in r["rows"]} == {"ready"}
    assert count(conn) == before and count(conn, "audit_log") == log

    r = patient_import.import_patients(conn, users["north.reception"], f, check_only=False)
    assert r["accepted"] == 2 and count(conn) == before + 2
    p = db.one(conn, "SELECT * FROM patients WHERE mrn = ?", (r["rows"][0]["patient"]["mrn"],))
    assert (p["first_name"], p["birth_date"], p["gender"], p["phone"], p["sms_opt_in"]) == ("Asha", "1990-04-15", "F", "5550001111", 0)
    again = patient_import.import_patients(conn, users["north.reception"], f, check_only=False)
    assert again["accepted"] == 0 and again["duplicates"] == 2 and count(conn) == before + 2


def test_bad_rows_are_reported_and_good_rows_kept(conn, users):
    f = xlsx(GOOD, [None] * 7, GOOD,
             ["", "NoFirst", "1990-01-01", "F"], ["Bad", "Date", "15/04/1990", "F"], ["Bad", "Gender", "1990-01-01", "x"],
             ["Bad", "Sms", "1990-01-01", "F", None, "maybe"], ["Bad", "Handicap", "1990-01-01", "F", None, None, "abc"])
    r = patient_import.import_patients(conn, users["north.reception"], f, check_only=False)
    assert [(x["row"], x["status"]) for x in r["rows"]] == [(2, "registered"), (4, "duplicate")] + [(n, "error") for n in range(5, 10)]
    assert "row 2 of this file" in r["rows"][1]["message"]


def test_bad_files_and_roles(conn, users):
    u = users["north.reception"]
    for content, text in [(b"", "choose"), (b"not excel", "could not be read"), (xlsx(), "no patient rows"),
                          (xlsx(["A"], head=["first_name"]), "missing column"),
                          (xlsx(*[GOOD] * (patient_import.MAX_ROWS + 1)), "at most")]:
        with pytest.raises(ValidationFailed, match=text):
            patient_import.import_patients(conn, u, content)
    with pytest.raises(Forbidden):
        patient_import.import_patients(conn, users["north.manager"], xlsx(GOOD))


def test_template_can_be_filled_and_uploaded(conn, users):
    wb = load_workbook(io.BytesIO(patient_import.template()))
    for i, v in enumerate(["Mina", "Templateson", datetime(2001, 2, 3), "F"], start=1):
        wb["Patients"].cell(2, i, v)
    out = io.BytesIO()
    wb.save(out)
    assert patient_import.import_patients(conn, users["admin"], out.getvalue())["accepted"] == 1
