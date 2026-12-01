"""Passwords, signed tokens and role-based access control (standard library only).

The prototype issues its own short-lived signed tokens. A real deployment would use the
Network's single sign-on (for example Microsoft Entra ID) and keep this permission table.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

import config
from backend.services.errors import Forbidden, Unauthorized

PBKDF2_ROUNDS = 120_000

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "receptionist":    {"view_availability", "book", "cancel", "confirm", "record_outcome",
                        "view_appointments", "view_patients", "create_patient", "view_contact_list"},
    "clinician":       {"view_availability", "view_appointments"},
    "clinic_manager":  {"view_availability", "view_appointments", "view_patients", "view_contact_list",
                        "view_forecast", "view_staff_plan", "view_reports", "view_model"},
    "network_manager": {"view_availability", "view_appointments", "view_contact_list", "view_forecast",
                        "view_staff_plan", "view_reports", "view_model"},
    "data_analyst":    {"view_forecast", "view_reports", "view_model", "run_models", "view_contact_list"},
    "admin":           {"view_availability", "book", "cancel", "confirm", "record_outcome", "view_appointments",
                        "view_patients", "create_patient", "view_contact_list", "view_forecast", "view_staff_plan",
                        "view_reports", "view_model", "run_models", "view_audit"},
}
NETWORK_WIDE_ROLES = {"network_manager", "data_analyst", "admin"}
# Roles that see patient names; analysts and network managers get de-identified rows.
IDENTIFIED_ROLES = {"receptionist", "clinician", "clinic_manager", "admin"}


def hash_password(password: str, salt: str | None = None) -> str:
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ROUNDS).hex()
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, digest = stored.split("$")
    except ValueError:
        return False
    test = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds)).hex()
    return hmac.compare_digest(test, digest)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def create_token(user: dict, hours: float | None = None, secret: str | None = None) -> str:
    payload = {"uid": user["user_id"], "role": user["role"], "clinics": sorted(user.get("clinic_ids", [])),
               "name": user.get("full_name", ""), "exp": int(time.time() + 3600 * (hours or config.TOKEN_HOURS))}
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64(hmac.new((secret or config.get_secret_key()).encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_token(token: str, secret: str | None = None) -> dict:
    try:
        body, sig = token.split(".")
    except (ValueError, AttributeError):
        raise Unauthorized("malformed token")
    expected = _b64(hmac.new((secret or config.get_secret_key()).encode(), body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        raise Unauthorized("invalid token signature")
    payload = json.loads(_unb64(body))
    if payload["exp"] < time.time():
        raise Unauthorized("token expired; please sign in again")
    return {"user_id": payload["uid"], "role": payload["role"], "clinic_ids": set(payload["clinics"]),
            "full_name": payload.get("name", "")}


def require(user: dict, permission: str) -> None:
    if permission not in ROLE_PERMISSIONS.get(user["role"], set()):
        raise Forbidden(f"role '{user['role']}' is not allowed to {permission.replace('_', ' ')}")


def clinic_scope(user: dict) -> set[int] | None:
    """None means every clinic; otherwise the set of clinic IDs the user may see."""
    return None if user["role"] in NETWORK_WIDE_ROLES else set(user["clinic_ids"])


def check_clinic(user: dict, clinic_id: int) -> None:
    scope = clinic_scope(user)
    if scope is not None and clinic_id not in scope:
        raise Forbidden("you do not have access to this clinic")
