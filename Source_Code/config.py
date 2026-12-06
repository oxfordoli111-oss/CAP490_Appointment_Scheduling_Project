"""Central settings for the prototype.

Values come from environment variables or a local `.env` file (see `.env.example` in the
project root). Nothing secret is stored in the code. If no SECRET_KEY is supplied, a random
one is created on first run and saved in `Source_Code/.local/secret_key` (git-ignored).
"""
from __future__ import annotations

import os
import secrets
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SOURCE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SOURCE_DIR.parent
LOCAL_DIR = SOURCE_DIR / ".local"          # machine-specific files, never committed


def _load_dotenv() -> None:
    """Read KEY=VALUE lines from the project-root .env file (no extra package needed)."""
    env_file = PROJECT_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()


def _path_setting(name: str, default: Path) -> Path:
    value = os.environ.get(name, "").strip()
    path = Path(value) if value else default
    return path if path.is_absolute() else (SOURCE_DIR / path).resolve()


DB_PATH = _path_setting("DB_PATH", LOCAL_DIR / "scheduling.db")
MODEL_PATH = _path_setting("MODEL_PATH", SOURCE_DIR / "machine_learning" / "models" / "noshow_logistic_v1.json")
PUBLIC_DATA_PATH = _path_setting("PUBLIC_DATA_PATH", PROJECT_DIR / "Dataset" / "public_noshow" / "appointments_clean.csv.gz")
API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
TOKEN_HOURS = float(os.environ.get("TOKEN_HOURS", "8"))
CONTACT_SHARE = float(os.environ.get("CONTACT_SHARE", "0.25"))   # share of bookings staff can contact
# Clinic time zone. Every "now" and "today" (booking page, API, dashboard) uses this,
# whatever the computer's own clock is set to.
TIMEZONE = os.environ.get("TIMEZONE", "Asia/Kathmandu").strip() or "Asia/Kathmandu"
_TZ = ZoneInfo(TIMEZONE)


def now() -> datetime:
    """Current clinic-local time (naive, so it compares with the stored 'YYYY-MM-DD HH:MM' strings)."""
    return datetime.now(_TZ).replace(tzinfo=None)


def today() -> date:
    """Current clinic-local date."""
    return now().date()


def get_secret_key() -> str:
    """Return SECRET_KEY from the environment, or a per-machine random key."""
    key = os.environ.get("SECRET_KEY", "").strip()
    if key:
        return key
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    key_file = LOCAL_DIR / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32), encoding="utf-8")
    return key_file.read_text(encoding="utf-8").strip()
