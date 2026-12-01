
import pytest

from backend import security
from backend.services.errors import Forbidden, Unauthorized


def test_password_hash_roundtrip():
    h = security.hash_password("correct horse")
    assert security.verify_password("correct horse", h)
    assert not security.verify_password("wrong", h)
    assert "correct horse" not in h


def test_short_password_rejected():
    with pytest.raises(ValueError):
        security.hash_password("short")


def test_token_roundtrip_and_tamper():
    user = {"user_id": 5, "role": "receptionist", "clinic_ids": [2], "full_name": "X"}
    tok = security.create_token(user, secret="k1")
    back = security.verify_token(tok, secret="k1")
    assert back["user_id"] == 5 and back["clinic_ids"] == {2}
    with pytest.raises(Unauthorized):
        security.verify_token(tok, secret="other-key")
    body, sig = tok.split(".")
    with pytest.raises(Unauthorized):
        security.verify_token(body[:-2] + "AA." + sig, secret="k1")


def test_expired_token_rejected():
    tok = security.create_token({"user_id": 1, "role": "admin", "clinic_ids": []}, hours=-0.001, secret="k")
    with pytest.raises(Unauthorized):
        security.verify_token(tok, secret="k")


@pytest.mark.parametrize("role,perm,allowed", [
    ("receptionist", "book", True), ("receptionist", "view_staff_plan", False),
    ("clinician", "book", False), ("clinic_manager", "view_staff_plan", True),
    ("data_analyst", "book", False), ("data_analyst", "run_models", True),
    ("network_manager", "view_audit", False), ("admin", "view_audit", True)])
def test_permission_matrix(role, perm, allowed):
    u = {"role": role, "clinic_ids": set()}
    if allowed:
        security.require(u, perm)
    else:
        with pytest.raises(Forbidden):
            security.require(u, perm)


def test_clinic_scope():
    assert security.clinic_scope({"role": "network_manager", "clinic_ids": set()}) is None
    assert security.clinic_scope({"role": "receptionist", "clinic_ids": {1}}) == {1}
    with pytest.raises(Forbidden):
        security.check_clinic({"role": "receptionist", "clinic_ids": {1}}, 2)
