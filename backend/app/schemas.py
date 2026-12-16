"""Request and response shapes for the API (validated by Pydantic)."""

import re
import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PHONE_RE = re.compile(r"^\+?[1-9]\d{9,14}$")
Slot = Literal["morning", "afternoon", "night"]
Weekday = Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def check_phone(value: str) -> str:
    value = value.replace(" ", "").replace("-", "")
    if not PHONE_RE.match(value):
        raise ValueError("phone must look like +919800000001")
    return value


# --- Families and parents ----------------------------------------------------

class FamilyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    owner_name: str = Field(min_length=1, max_length=100)


class ParentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str
    language: Literal["hi", "en"] = "hi"
    morning_time: time = time(8, 0)
    afternoon_time: time = time(14, 0)
    night_time: time = time(21, 0)

    _phone = field_validator("phone")(check_phone)


class ParentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    phone: str
    language: str
    consent_status: str
    morning_time: time
    afternoon_time: time
    night_time: time


class FamilyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    role: str  # the current user's role in this family
    parents: list[ParentOut]


# --- Prescriptions -------------------------------------------------------------

class PrescriptionOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID
    status: str
    created_at: datetime
    prompt_version: str | None
    # The AI's reading, with `needs_review` added to each low-confidence medicine.
    extracted: dict | None
    approved: dict | None
    approved_at: datetime | None


class ApprovedMedicine(BaseModel):
    """One medicine as the earner approved it (after any edits).

    The checks here stop a schedule that can't work from being saved, for
    example a daily medicine with no time, or an SOS medicine with a reminder.
    """

    name: str = Field(min_length=1, max_length=120)
    strength: str | None = Field(default=None, max_length=40)
    form: str | None = Field(default=None, max_length=20)
    units_per_dose: float | None = Field(default=None, gt=0, le=20)
    frequency: Literal["daily", "weekly", "as_needed"]
    timings: list[Slot] = []
    days_of_week: list[Weekday] = []
    duration_days: int | None = Field(default=None, gt=0, le=3650)
    instructions: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def schedule_makes_sense(self):
        if len(set(self.timings)) != len(self.timings):
            raise ValueError(f"{self.name}: a time of day is listed twice")
        if self.frequency == "as_needed":
            if self.timings or self.days_of_week:
                raise ValueError(f"{self.name}: as-needed (SOS) medicines can't have reminder "
                                 "times")
        else:
            if not self.timings:
                raise ValueError(f"{self.name}: choose at least one time of day")
            if self.frequency == "weekly" and not self.days_of_week:
                raise ValueError(f"{self.name}: choose the day for a weekly medicine")
            if self.frequency == "daily" and self.days_of_week:
                raise ValueError(f"{self.name}: daily medicines don't take days of the week")
        return self


class ApproveRequest(BaseModel):
    medicines: list[ApprovedMedicine] = Field(min_length=1)


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slot: str
    time_of_day: time
    days_of_week: list[str]


class MedicineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    strength: str | None
    form: str | None
    units_per_dose: float | None
    frequency: str
    instructions: str | None
    start_date: date
    end_date: date | None
    source: str
    prescription_id: uuid.UUID | None
    schedules: list[ScheduleOut]


# --- Doses and alerts (dashboard) -------------------------------------------------

class DoseEventOut(BaseModel):
    id: uuid.UUID
    medicine_name: str
    strength: str | None
    slot: str
    scheduled_at: datetime
    status: str
    reminded_at: datetime | None
    followed_up_at: datetime | None
    resolved_at: datetime | None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    parent_id: uuid.UUID
    kind: str
    status: str
    details: dict
    created_at: datetime
    acknowledged_at: datetime | None
