"""Master patient index: register and search patients (synthetic data only in this prototype)."""
from __future__ import annotations

from datetime import datetime

import config
from backend.security import require
from backend.services import audit
from backend.services.errors import Conflict, ValidationFailed
from database.db import now_str, one, rows, transaction


def validate_patient(p: dict) -> dict:
    out = {}
    for f in ("first_name", "last_name"):
        v = str(p.get(f, "")).strip()
        if not v or len(v) > 60:
            raise ValidationFailed(f"{f} is required (1-60 characters)")
        out[f] = v.title()
    try:
        bd = datetime.strptime(str(p.get("birth_date")), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationFailed("birth_date must be YYYY-MM-DD")
    if bd > config.today() or bd.year < config.today().year - 110:
        raise ValidationFailed("birth_date is not plausible")
    out["birth_date"] = bd.isoformat()
    g = str(p.get("gender", "")).upper()[:1]
    if g not in ("F", "M"):
        raise ValidationFailed("gender must be F or M")
    out["gender"] = g
    phone = str(p.get("phone") or "").strip()
    if phone and not all(ch.isdigit() or ch in "+- " for ch in phone):
        raise ValidationFailed("phone may contain only digits, spaces, + and -")
    out["phone"] = phone or None
    for f in ("sms_opt_in", "hypertension", "diabetes", "alcoholism"):
        out[f] = 1 if p.get(f, 1 if f == "sms_opt_in" else 0) in (1, True, "1", "true", "yes") else 0
    h = int(p.get("handicap", 0) or 0)
    if not 0 <= h <= 4:
        raise ValidationFailed("handicap must be 0-4")
    out["handicap"] = h
    return out


def possible_matches(conn, first_name: str, last_name: str, birth_date: str, phone: str | None) -> list[dict]:
    return rows(conn, """SELECT patient_id, mrn, first_name, last_name, birth_date, phone FROM patients
                         WHERE (lower(last_name) = lower(?) AND birth_date = ?) OR (? IS NOT NULL AND phone = ?)
                         LIMIT 10""", (last_name, birth_date, phone, phone))


def insert_patient(conn, user: dict, p: dict, source: str | None = None) -> dict:
    """Save one validated patient. Call inside a transaction, after the duplicate check."""
    next_no = one(conn, "SELECT COALESCE(MAX(patient_id), 0) + 1 AS n FROM patients")["n"]
    mrn = f"SYN{next_no:06d}"
    cur = conn.execute("""INSERT INTO patients (mrn, first_name, last_name, birth_date, gender, phone, sms_opt_in,
                          hypertension, diabetes, alcoholism, handicap, created_at)
                          VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (mrn, p["first_name"], p["last_name"], p["birth_date"], p["gender"], p["phone"], p["sms_opt_in"],
                        p["hypertension"], p["diabetes"], p["alcoholism"], p["handicap"], now_str()))
    audit.log(conn, user["user_id"], "create", "patient", cur.lastrowid, {"mrn": mrn, **({"source": source} if source else {})})
    return one(conn, "SELECT * FROM patients WHERE patient_id = ?", (cur.lastrowid,))


def create_patient(conn, user: dict, data: dict, allow_possible_duplicate: bool = False) -> dict:
    require(user, "create_patient")
    p = validate_patient(data)
    with transaction(conn):
        matches = possible_matches(conn, p["first_name"], p["last_name"], p["birth_date"], p["phone"])
        if matches and not allow_possible_duplicate:
            raise Conflict("possible existing patient: " + "; ".join(
                f"{m['mrn']} {m['first_name']} {m['last_name']} ({m['birth_date']})" for m in matches)
                + ". Use the existing record, or confirm this is a different person.")
        return insert_patient(conn, user, p)


def search_patients(conn, user: dict, text: str, limit: int = 20) -> list[dict]:
    require(user, "view_patients")
    text = (text or "").strip()
    if len(text) < 2:
        raise ValidationFailed("type at least 2 characters")
    like = f"%{text}%"
    return rows(conn, """SELECT patient_id, mrn, first_name, last_name, birth_date, gender, phone FROM patients
                         WHERE mrn LIKE ? OR first_name LIKE ? OR last_name LIKE ? OR phone LIKE ?
                         ORDER BY last_name, first_name LIMIT ?""", (like, like, like, like, min(limit, 100)))
