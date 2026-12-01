"""Create the prototype database with synthetic demonstration data.

Run from the Source_Code folder:
    python -m database.init_db            # create (refuses to overwrite)
    python -m database.init_db --reset    # delete and recreate

Creates demo users with ONE random password, printed once and saved to
Source_Code/.local/demo_credentials.txt (git-ignored). No password is stored in the code.
"""
from __future__ import annotations

import secrets
import sys
from datetime import date
from pathlib import Path

import config
from backend.security import hash_password
from backend.services import forecasting_service, predictions
from database import db, synthetic
from machine_learning.scorer import get_model

DEMO_USERS = [  # username, full name, role, clinic codes (empty = network-wide role)
    ("admin", "System Administrator", "admin", []),
    ("network.manager", "Network Operations Manager", "network_manager", []),
    ("analyst", "Data Analyst", "data_analyst", []),
    ("north.reception", "North Reception Desk", "receptionist", ["NOR"]),
    ("central.reception", "Central Reception Desk", "receptionist", ["CEN"]),
    ("east.reception", "East Reception Desk", "receptionist", ["EAS"]),
    ("south.reception", "South Reception Desk", "receptionist", ["SOU"]),
    ("north.manager", "North Clinic Manager", "clinic_manager", ["NOR"]),
    ("central.manager", "Central Clinic Manager", "clinic_manager", ["CEN"]),
    ("dr.sharma", "Dr A. Sharma", "clinician", ["NOR", "CEN"]),
]


def build(db_path: Path | str | None = None, today: date | None = None, password: str | None = None,
          quiet: bool = False, **gen_kwargs) -> dict:
    path = Path(db_path or config.DB_PATH)
    conn = db.connect(path)
    db.create_schema(conn)
    model = get_model(str(config.MODEL_PATH))
    with db.transaction(conn):
        summary = synthetic.generate(conn, model, today=today, **gen_kwargs)
        password = password or secrets.token_urlsafe(9)
        codes = {r["code"]: r["clinic_id"] for r in db.rows(conn, "SELECT code, clinic_id FROM clinics")}
        for username, name, role, clinic_codes in DEMO_USERS:
            cur = conn.execute("INSERT INTO users (username, full_name, role, password_hash) VALUES (?,?,?,?)",
                               (username, name, role, hash_password(password)))
            conn.executemany("INSERT INTO user_clinics (user_id, clinic_id) VALUES (?,?)",
                             [(cur.lastrowid, codes[c]) for c in clinic_codes])
    now = f"{summary['today']} 08:00"
    # back-fill risk scores as they would have been made the day before each past visit, plus upcoming ones
    past_ids = [r["appointment_id"] for r in db.rows(conn, """SELECT a.appointment_id FROM appointments a JOIN slots s USING (slot_id)
                 WHERE a.status IN ('attended','no_show') AND s.start_time >= date(?, '-28 days')""", (now,))]
    for i in range(0, len(past_ids), 2000):
        predictions.score_appointments(conn, None, past_ids[i:i + 2000], now)
    # these scores stand for the nightly run the day before each visit
    conn.execute("""UPDATE predictions SET scored_at = (SELECT datetime(s.start_time, '-1 day') FROM appointments a
                    JOIN slots s USING (slot_id) WHERE a.appointment_id = predictions.appointment_id)
                    WHERE scored_at = ?""", (now,))
    summary["scored_upcoming"] = predictions.score_upcoming(conn, None, days=21, now=now)["scored"]
    summary["forecast_rows"] = forecasting_service.run_forecasts(conn, None, horizon=10, today=summary["today"])["rows"]
    conn.close()
    summary["password"] = password
    if not quiet:
        config.LOCAL_DIR.mkdir(parents=True, exist_ok=True)
        cred = config.LOCAL_DIR / "demo_credentials.txt"
        cred.write_text("Demo users (synthetic data only)\npassword for all: " + password + "\n" +
                        "\n".join(f"{u:18s} {r}" for u, _, r, _ in DEMO_USERS) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    path = Path(config.DB_PATH)
    if path.exists():
        if "--reset" not in sys.argv:
            sys.exit(f"Database already exists at {path}. Use --reset to recreate it.")
        for suffix in ("", "-wal", "-shm"):
            Path(str(path) + suffix).unlink(missing_ok=True)
    s = build(path)
    print(f"Created {path}")
    print(f"  {s['clinics']} clinics, {s['clinicians']} clinicians, {s['patients']} synthetic patients")
    print(f"  {s['slots']:,} slots, {s['appointments']:,} appointments, past no-show rate {100 * s['past_no_show_rate']:.1f}%")
    print(f"  {s['scored_upcoming']:,} upcoming appointments scored, {s['forecast_rows']} forecast rows")
    print(f"\nDemo password for every demo user: {s['password']}")
    print(f"(also saved in {config.LOCAL_DIR / 'demo_credentials.txt'})")
    print("Users: " + ", ".join(u for u, *_ in DEMO_USERS))


if __name__ == "__main__":
    main()
