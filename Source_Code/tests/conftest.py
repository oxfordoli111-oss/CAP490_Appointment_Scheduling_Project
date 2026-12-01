import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TODAY = date(2026, 6, 1)          # a Monday; fixed so results are repeatable
NOW = "2026-06-01 08:00"
PASSWORD = "test-password-123"


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    from database import init_db
    path = tmp_path_factory.mktemp("db") / "test.db"
    init_db.build(path, today=TODAY, password=PASSWORD, quiet=True, n_patients=600, weeks_back=8, weeks_ahead=2)
    return path


@pytest.fixture()
def conn(db_path, tmp_path):
    """A fresh copy of the session database for each test, so tests cannot affect each other."""
    import shutil
    from database import db
    copy = tmp_path / "copy.db"
    src = db.connect(db_path); src.execute("PRAGMA wal_checkpoint(FULL)"); src.close()
    shutil.copy(db_path, copy)
    c = db.connect(copy)
    yield c
    c.close()


def user_for(conn, username):
    from database import db
    u = db.one(conn, "SELECT * FROM users WHERE username = ?", (username,))
    u["clinic_ids"] = {r["clinic_id"] for r in db.rows(conn, "SELECT clinic_id FROM user_clinics WHERE user_id = ?", (u["user_id"],))}
    return u


@pytest.fixture()
def users(conn):
    return {n: user_for(conn, n) for n in ["admin", "network.manager", "analyst", "north.reception",
                                            "central.reception", "north.manager", "dr.sharma"]}
