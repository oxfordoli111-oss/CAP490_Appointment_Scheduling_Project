"""Request bodies for the API (validated by pydantic before reaching the services)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


class BookingRequest(BaseModel):
    slot_id: int = Field(gt=0)
    patient_id: int = Field(gt=0)


class CancelRequest(BaseModel):
    reason: str = Field(default="", max_length=200)


class OutcomeRequest(BaseModel):
    outcome: Literal["attended", "no_show"]


class PatientCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=60)
    last_name: str = Field(min_length=1, max_length=60)
    birth_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    gender: Literal["F", "M"]
    phone: str | None = Field(default=None, max_length=30)
    sms_opt_in: bool = True
    hypertension: bool = False
    diabetes: bool = False
    alcoholism: bool = False
    handicap: int = Field(default=0, ge=0, le=4)
    confirm_new_person: bool = False      # set True after checking a possible-duplicate warning


class PlanRequest(BaseModel):
    start_day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    days: int = Field(default=5, ge=1, le=21)
    visit_minutes: float = Field(default=20, gt=0, le=240)
    clinician_hours: float = Field(default=6, gt=0, le=12)
    visits_per_room: float = Field(default=21, gt=0, le=100)
    contact_share: float = Field(default=0.25, gt=0, le=1)
    contact_minutes: float = Field(default=5, gt=0, le=60)
    outreach_hours: float = Field(default=4, gt=0, le=12)
    fallback_no_show_rate: float = Field(default=0.18, ge=0, lt=1)
