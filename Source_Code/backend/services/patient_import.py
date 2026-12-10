"""Register many patients from one Excel file (synthetic data only in this prototype).

Each row follows the same rules as registering one patient by hand. A check run does exactly
what the import does and then rolls back, so the preview always matches the real result.
"""
from __future__ import annotations

import io
import zipfile
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from backend.security import require
from backend.services import audit
from backend.services.errors import ServiceError, ValidationFailed
from backend.services.patients import insert_patient, possible_matches, validate_patient
from database.db import transaction

MAX_BYTES = 2 * 1024 * 1024
MAX_UNZIPPED = 50 * 1024 * 1024      # an .xlsx is a zip; refuse files that expand hugely
MAX_ROWS = 500
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

REQUIRED = ["first_name", "last_name", "birth_date", "gender"]
YES_NO = ["sms_opt_in", "hypertension", "diabetes", "alcoholism"]
COLUMNS = REQUIRED + ["phone"] + YES_NO + ["handicap"]
ALIASES = {"firstname": "first_name", "lastname": "last_name", "surname": "last_name", "dob": "birth_date",
           "date_of_birth": "birth_date", "birthdate": "birth_date", "sex": "gender", "phone_number": "phone",
           "mobile": "phone", "sms_ok": "sms_opt_in"}


class _CheckOnly(Exception):
    """Raised to roll back a check run."""


def template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Patients"
    ws.append(COLUMNS)
    for i, name in enumerate(COLUMNS, start=1):
        ws.cell(1, i).font = Font(bold=True)
        ws.column_dimensions[ws.cell(1, i).column_letter].width = 18
    for r in range(2, MAX_ROWS + 2):
        ws.cell(r, COLUMNS.index("birth_date") + 1).number_format = "yyyy-mm-dd"
        ws.cell(r, COLUMNS.index("phone") + 1).number_format = "@"       # keep + and leading zeros
    ws.freeze_panes = "A2"
    info = wb.create_sheet("How to fill")
    for line in (["Column", "Required", "What to enter", "Example"],
                 ["first_name", "yes", "1-60 characters", "Asha"],
                 ["last_name", "yes", "1-60 characters", "Example"],
                 ["birth_date", "yes", "Excel date or YYYY-MM-DD", "1990-04-15"],
                 ["gender", "yes", "F or M", "F"],
                 ["phone", "no", "Digits, spaces, + and -", "+000-555-0100"],
                 ["sms_opt_in", "no", "yes or no (blank = yes)", "yes"],
                 ["hypertension", "no", "yes or no (blank = no)", "no"],
                 ["diabetes", "no", "yes or no (blank = no)", "no"],
                 ["alcoholism", "no", "yes or no (blank = no)", "no"],
                 ["handicap", "no", "0 to 4 (blank = 0)", 0],
                 [],
                 [f"Enter patients on the 'Patients' sheet, one per row, at most {MAX_ROWS}. Use synthetic data only."]):
        info.append(line)
    for cell in info[1]:
        cell.font = Font(bold=True)
    for col, width in zip("ABCD", (18, 12, 32, 18)):
        info.column_dimensions[col].width = width
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():      # Excel stores typed numbers as 9800000000.0
        v = int(v)
    return str(v).strip()


def _clean(raw: dict) -> dict:
    """Turn Excel cell values into the plain values that validate_patient expects."""
    out = {f: _text(raw.get(f)) for f in ("first_name", "last_name", "phone")}
    bd = raw.get("birth_date")
    out["birth_date"] = (bd.date() if isinstance(bd, datetime) else bd).isoformat() if isinstance(bd, date) else _text(bd)
    gender = _text(raw.get("gender")).lower()
    out["gender"] = {"f": "F", "female": "F", "m": "M", "male": "M"}.get(gender, "")
    for f in YES_NO:
        v = _text(raw.get(f)).lower()
        if v in ("yes", "y", "true", "1"):
            out[f] = 1
        elif v in ("no", "n", "false", "0"):
            out[f] = 0
        elif v:
            raise ValidationFailed(f"{f} must be yes or no")
    h = _text(raw.get("handicap"))
    if h not in ("", "0", "1", "2", "3", "4"):
        raise ValidationFailed("handicap must be 0-4")
    out["handicap"] = int(h or 0)
    return out


def read_rows(content: bytes) -> list[tuple[int, dict]]:
    """Return (Excel row number, {column: value}) for every non-empty row of the first sheet."""
    if not content:
        raise ValidationFailed("choose an Excel file first")
    if len(content) > MAX_BYTES:
        raise ValidationFailed("the file is larger than 2 MB")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            too_big = sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED
        if not too_big:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.worksheets[0]
            ws.reset_dimensions()                    # do not trust the size written in the file
            lines = ws.iter_rows(values_only=True)
            header = next(lines, ())
            found, blank_run = [], 0
            names = [_text(h).lower().rstrip("*").strip().replace(" ", "_").replace("-", "_") for h in header]
            names = [ALIASES.get(n, n) for n in names]
            for number, line in enumerate(lines, start=2):
                if not any(_text(v) for v in line):
                    blank_run += 1
                    if blank_run > 2 * MAX_ROWS:     # formatted but empty rows at the end
                        break
                    continue
                blank_run = 0
                found.append((number, {n: v for n, v in zip(names, line) if n in COLUMNS}))
                if len(found) > MAX_ROWS:
                    break
    except Exception:                                # noqa: BLE001 - any damaged or non-Excel file
        raise ValidationFailed("this file could not be read; save it as an Excel workbook (.xlsx) and try again")
    if too_big:
        raise ValidationFailed("the file is too large when opened")
    missing = [c for c in REQUIRED if c not in names]
    if missing:
        raise ValidationFailed("missing column(s) in row 1: " + ", ".join(missing) + ". Download the template to see the layout.")
    repeated = sorted({n for n in names if n in COLUMNS and names.count(n) > 1})
    if repeated:
        raise ValidationFailed("column(s) appear more than once: " + ", ".join(repeated))
    if not found:
        raise ValidationFailed("the first sheet has no patient rows")
    if len(found) > MAX_ROWS:
        raise ValidationFailed(f"at most {MAX_ROWS} patients per file; split the file and upload each part")
    return found


def import_patients(conn, user: dict, content: bytes, check_only: bool = True) -> dict:
    """Register every valid, new row. Rows with errors and possible duplicates are reported and skipped."""
    require(user, "create_patient")
    source = read_rows(content)
    results: list[dict] = []
    in_file: dict[int, int] = {}                     # patient_id -> Excel row, for duplicates inside the file
    try:
        with transaction(conn):
            for number, raw in source:
                item = {"row": number, "name": f"{_text(raw.get('first_name'))} {_text(raw.get('last_name'))}".strip()}
                results.append(item)
                try:
                    p = validate_patient(_clean(raw))
                except ServiceError as exc:
                    item.update(status="error", message=exc.message)
                    continue
                item.update(name=f"{p['first_name']} {p['last_name']}", birth_date=p["birth_date"])
                matches = possible_matches(conn, p["first_name"], p["last_name"], p["birth_date"], p["phone"])
                if matches:
                    m = matches[0]
                    where = f"row {in_file[m['patient_id']]} of this file" if m["patient_id"] in in_file else m["mrn"]
                    item.update(status="duplicate",
                                message=f"possible match with {where}: {m['first_name']} {m['last_name']} ({m['birth_date']})")
                    continue
                saved = insert_patient(conn, user, p, source="excel")
                in_file[saved["patient_id"]] = number
                item.update(status="ready" if check_only else "registered", message="")
                if not check_only:
                    item["patient"] = {k: saved[k] for k in ("patient_id", "mrn", "first_name", "last_name", "birth_date")}
            if check_only:
                raise _CheckOnly
            audit.log(conn, user["user_id"], "import", "patient", None, {"rows": len(results), "registered": len(in_file)})
    except _CheckOnly:
        pass
    count = lambda s: sum(r["status"] == s for r in results)      # noqa: E731
    return {"kind": "booking_operation", "check_only": check_only, "total": len(results), "accepted": len(in_file),
            "duplicates": count("duplicate"), "errors": count("error"), "rows": results}
