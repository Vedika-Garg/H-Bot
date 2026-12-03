
"""Hospital appointment business logic."""

import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.models import (
    Patient,
    Doctor,
    Schedule,
    Slot,
    Appointment,
)


TZ = ZoneInfo(os.getenv("APP_TZ", "Asia/Kolkata"))


def now():
    """Return the current hospital-local time."""
    return datetime.now(TZ)


def check_patient(db, pid, phone):
    """Verify that the patient ID matches the registered phone."""

    patient = db.get(Patient, pid)

    if not patient or patient.phone != phone:
        raise HTTPException(
            status_code=403,
            detail="Patient ID and registered contact number do not match"
        )

    return patient


def make_slots(db, days=30):
    """Generate 30-minute appointment slots from doctor schedules."""

    today = now().date()
    count = 0

    try:
        schedules = db.scalars(select(Schedule)).all()

        for schedule in schedules:
            for offset in range(days):
                day = today + timedelta(days=offset)

                if day.weekday() != schedule.weekday:
                    continue

                cursor = datetime.combine(day, schedule.start)
                end = datetime.combine(day, schedule.end)

                while cursor + timedelta(minutes=30) <= end:
                    start = cursor.time()
                    finish = (
                        cursor + timedelta(minutes=30)
                    ).time()

                    existing = db.scalar(
                        select(Slot.id).where(
                            Slot.doctor_id == schedule.doctor_id,
                            Slot.day == day,
                            Slot.start == start
                        )
                    )

                    if existing is None:
                        db.add(
                            Slot(
                                doctor_id=schedule.doctor_id,
                                day=day,
                                start=start,
                                end=finish,
                                status="available"
                            )
                        )
                        count += 1

                    cursor += timedelta(minutes=30)

        db.commit()
        return count

    except Exception:
        db.rollback()
        raise


def slot_future(slot):
    """Check whether an appointment slot is in the future."""

    slot_datetime = datetime.combine(
        slot.day,
        slot.start,
        tzinfo=TZ
    )

    return slot_datetime > now()


def appointment_view(db, appointment):
    """Convert an appointment into a readable response."""

    slot = db.get(Slot, appointment.slot_id)
    doctor = db.get(Doctor, appointment.doctor_id)

    return {
        "appointment_id": appointment.id,
        "patient_id": appointment.patient_id,
        "doctor_id": appointment.doctor_id,
        "doctor": doctor.name,
        "slot_id": appointment.slot_id,
        "date": slot.day.isoformat(),
        "time": slot.start.strftime("%H:%M"),
        "status": appointment.status,
        "reason": appointment.reason
    }


def owned(db, aid, pid, phone):
    """Verify that an appointment belongs to the patient."""

    check_patient(db, pid, phone)

    appointment = db.get(Appointment, aid)

    if not appointment or appointment.patient_id != pid:
        raise HTTPException(
            status_code=404,
            detail="Appointment not found for this patient"
        )

    return appointment


def book(db, p):
    """Book a slot safely using a PostgreSQL row lock."""

    try:
        check_patient(db, p.patient_id, p.phone)

        slot = db.scalar(
            select(Slot)
            .where(Slot.id == p.slot_id)
            .with_for_update()
        )

        if (
            slot is None
            or slot.doctor_id != p.doctor_id
            or slot.status != "available"
            or not slot_future(slot)
        ):
            raise HTTPException(
                status_code=409,
                detail="Slot unavailable, invalid or in the past"
            )

        slot.status = "booked"

        appointment = Appointment(
            patient_id=p.patient_id,
            doctor_id=p.doctor_id,
            slot_id=slot.id,
            reason=p.reason
        )

        db.add(appointment)
        db.commit()
        db.refresh(appointment)

        return appointment_view(db, appointment)

    except Exception:
        db.rollback()
        raise


def reschedule(db, aid, p):
    """Reschedule an appointment using consistent row locking."""

    try:
        check_patient(db, p.patient_id, p.phone)

        # Lock the appointment first.
        appointment = db.scalar(
            select(Appointment)
            .where(
                Appointment.id == aid,
                Appointment.patient_id == p.patient_id
            )
            .with_for_update()
        )

        if appointment is None:
            raise HTTPException(
                status_code=404,
                detail="Appointment not found for this patient"
            )

        if appointment.status != "booked":
            raise HTTPException(
                status_code=409,
                detail="Only booked appointments can be rescheduled"
            )

        # Lock both slots in a deterministic order.
        slot_ids = sorted({
            appointment.slot_id,
            p.new_slot_id
        })

        slots = db.scalars(
            select(Slot)
            .where(Slot.id.in_(slot_ids))
            .order_by(Slot.id)
            .with_for_update()
        ).all()

        slot_map = {slot.id: slot for slot in slots}

        old_slot = slot_map.get(appointment.slot_id)
        new_slot = slot_map.get(p.new_slot_id)

        if old_slot is None or not slot_future(old_slot):
            raise HTTPException(
                status_code=409,
                detail="Past appointments cannot be rescheduled online"
            )

        if (
            new_slot is None
            or new_slot.id == old_slot.id
            or new_slot.status != "available"
            or new_slot.doctor_id != appointment.doctor_id
            or not slot_future(new_slot)
        ):
            raise HTTPException(
                status_code=409,
                detail="New slot unavailable or incompatible"
            )

        old_slot.status = "available"
        new_slot.status = "booked"
        appointment.slot_id = new_slot.id

        db.commit()
        db.refresh(appointment)

        return appointment_view(db, appointment)

    except Exception:
        db.rollback()
        raise


def cancel(db, aid, pid, phone):
    """Cancel an appointment and release its slot."""

    try:
        check_patient(db, pid, phone)

        # Lock the appointment before changing it.
        appointment = db.scalar(
            select(Appointment)
            .where(
                Appointment.id == aid,
                Appointment.patient_id == pid
            )
            .with_for_update()
        )

        if appointment is None:
            raise HTTPException(
                status_code=404,
                detail="Appointment not found for this patient"
            )

        if appointment.status != "booked":
            raise HTTPException(
                status_code=409,
                detail="Appointment is not active"
            )

        slot = db.scalar(
            select(Slot)
            .where(Slot.id == appointment.slot_id)
            .with_for_update()
        )

        if slot is None or not slot_future(slot):
            raise HTTPException(
                status_code=409,
                detail="Past appointments cannot be cancelled online"
            )

        appointment.status = "cancelled"
        slot.status = "available"

        db.commit()
        db.refresh(appointment)

        return appointment_view(db, appointment)

    except Exception:
        db.rollback()
        raise
