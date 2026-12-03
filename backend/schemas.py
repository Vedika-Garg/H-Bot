
"""Pydantic request schemas for HBot."""

from datetime import time
from pydantic import BaseModel, Field


class PatientIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    age: int = Field(ge=0, le=120)
    phone: str = Field(
        min_length=7,
        max_length=20,
        pattern=r"^\+?[0-9]{7,15}$"
    )


class Verify(BaseModel):
    patient_id: int = Field(gt=0)
    phone: str


class ScheduleIn(BaseModel):
    doctor_id: int = Field(gt=0)
    weekday: int = Field(ge=0, le=6)
    start: time
    end: time


class Booking(BaseModel):
    patient_id: int = Field(gt=0)
    phone: str
    doctor_id: int = Field(gt=0)
    slot_id: int = Field(gt=0)
    reason: str = Field(default="", max_length=500)


class Change(BaseModel):
    patient_id: int = Field(gt=0)
    phone: str
    new_slot_id: int = Field(gt=0)
