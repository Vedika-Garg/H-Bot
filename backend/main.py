
from datetime import date

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import (
    Patient, Doctor, Department,
    Schedule, Slot, Appointment
)
from backend.schemas import (
    PatientIn, Verify, ScheduleIn, Booking, Change
)
from backend.service import (
    check_patient, make_slots, book, reschedule,
    cancel, owned, appointment_view, slot_future, now
)


app = FastAPI(
    title="HBot Hospital REST API",
    version="1.0",
    description="Hospital management APIs for patients, doctors and appointments."
)


# ---------------- HEALTH ----------------

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


# ---------------- PATIENTS ----------------

@app.post("/patients/", tags=["Patients"])
def register(p: PatientIn, db: Session = Depends(get_db)):
    obj = Patient(**p.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)

    return {
        "patient_id": obj.id,
        "name": obj.name,
        "age": obj.age,
        "phone": obj.phone
    }


@app.post("/patients/verify", tags=["Patients"])
def verify(p: Verify, db: Session = Depends(get_db)):
    obj = check_patient(db, p.patient_id, p.phone)

    return {
        "verified": True,
        "patient_id": obj.id,
        "name": obj.name
    }


@app.get("/patients/{patient_id}", tags=["Patients"])
def patient(
    patient_id: int,
    phone: str,
    db: Session = Depends(get_db)
):
    p = check_patient(db, patient_id, phone)

    return {
        "patient_id": p.id,
        "name": p.name,
        "age": p.age,
        "phone": p.phone
    }


# ---------------- DEPARTMENTS ----------------

@app.get("/departments/", tags=["Departments"])
def departments(db: Session = Depends(get_db)):
    return [
        {
            "id": d.id,
            "name": d.name,
            "description": d.description
        }
        for d in db.scalars(
            select(Department).order_by(Department.name)
        )
    ]


# ---------------- DOCTORS ----------------

def doctor_dict(db, d):
    dept = db.get(Department, d.department_id)

    return {
        "id": d.id,
        "name": d.name,
        "department": dept.name,
        "qualification": d.qualification,
        "experience": d.experience,
        "phone": d.phone,
        "fee": d.fee
    }


@app.get("/doctors/", tags=["Doctors"])
def doctors(db: Session = Depends(get_db)):
    return [
        doctor_dict(db, d)
        for d in db.scalars(
            select(Doctor).order_by(Doctor.name)
        )
    ]


@app.get("/doctors/search", tags=["Doctor Search"])
def doctor_search(
    name: str | None = None,
    department: str | None = None,
    weekday: int | None = None,
    db: Session = Depends(get_db)
):
    q = select(Doctor).join(Department)

    if name:
        q = q.where(Doctor.name.ilike("%" + name + "%"))

    if department:
        q = q.where(
            Department.name.ilike("%" + department + "%")
        )

    if weekday is not None:
        q = q.join(Schedule).where(
            Schedule.weekday == weekday
        )

    return [
        doctor_dict(db, d)
        for d in db.scalars(q.distinct())
    ]


@app.get("/doctors/{doctor_id}", tags=["Doctors"])
def doctor(doctor_id: int, db: Session = Depends(get_db)):
    d = db.get(Doctor, doctor_id)

    if not d:
        raise HTTPException(404, "Doctor not found")

    return doctor_dict(db, d)


# ---------------- SCHEDULES ----------------

@app.get("/schedules/doctor/{doctor_id}", tags=["Schedules"])
def schedules(
    doctor_id: int,
    db: Session = Depends(get_db)
):
    return [
        {
            "id": s.id,
            "doctor_id": s.doctor_id,
            "weekday": s.weekday,
            "start": str(s.start),
            "end": str(s.end)
        }
        for s in db.scalars(
            select(Schedule).where(
                Schedule.doctor_id == doctor_id
            )
        )
    ]


@app.post("/schedules/", tags=["Schedules"])
def add_schedule(
    p: ScheduleIn,
    db: Session = Depends(get_db)
):
    if p.end <= p.start:
        raise HTTPException(400, "Invalid time range")

    if not db.get(Doctor, p.doctor_id):
        raise HTTPException(404, "Doctor not found")

    s = Schedule(**p.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)

    make_slots(db)

    return {"schedule_id": s.id}


@app.put("/schedules/{schedule_id}", tags=["Schedules"])
def change_schedule(
    schedule_id: int,
    p: ScheduleIn,
    db: Session = Depends(get_db)
):
    s = db.get(Schedule, schedule_id)

    if not s:
        raise HTTPException(404, "Schedule not found")

    if p.end <= p.start:
        raise HTTPException(400, "Invalid time range")

    # Existing slots are retained to preserve appointment history.
    for k, v in p.model_dump().items():
        setattr(s, k, v)

    db.commit()
    make_slots(db)

    return {
        "schedule_id": s.id,
        "updated": True
    }


# ---------------- SLOTS ----------------

@app.post("/slots/generate", tags=["Appointment Slots"])
def generate(db: Session = Depends(get_db)):
    return {"created": make_slots(db, 30)}


@app.get("/slots/available", tags=["Appointment Slots"])
def slots(
    doctor_id: int | None = None,
    slot_date: date | None = None,
    db: Session = Depends(get_db)
):
    q = select(Slot).where(
        Slot.status == "available",
        Slot.day >= now().date()
    )

    if doctor_id is not None:
        q = q.where(Slot.doctor_id == doctor_id)

    if slot_date:
        q = q.where(Slot.day == slot_date)

    rows = db.scalars(
        q.order_by(Slot.day, Slot.start).limit(200)
    ).all()

    return [
        {
            "id": s.id,
            "doctor_id": s.doctor_id,
            "date": str(s.day),
            "start": str(s.start),
            "end": str(s.end)
        }
        for s in rows if slot_future(s)
    ]


# ---------------- APPOINTMENTS ----------------

@app.post("/appointments/", tags=["Appointment Booking"])
def create_booking(
    p: Booking,
    db: Session = Depends(get_db)
):
    return book(db, p)


@app.get(
    "/appointments/patient/{patient_id}",
    tags=["Appointments"]
)
def patient_appointments(
    patient_id: int,
    phone: str,
    db: Session = Depends(get_db)
):
    check_patient(db, patient_id, phone)

    return [
        appointment_view(db, a)
        for a in db.scalars(
            select(Appointment)
            .where(Appointment.patient_id == patient_id)
            .order_by(Appointment.id.desc())
        )
    ]


@app.get(
    "/appointments/{appointment_id}",
    tags=["Appointments"]
)
def get_appointment(
    appointment_id: int,
    patient_id: int,
    phone: str,
    db: Session = Depends(get_db)
):
    return appointment_view(
        db,
        owned(db, appointment_id, patient_id, phone)
    )


@app.put(
    "/appointments/{appointment_id}",
    tags=["Appointment Rescheduling"]
)
def update_booking(
    appointment_id: int,
    p: Change,
    db: Session = Depends(get_db)
):
    return reschedule(db, appointment_id, p)


@app.delete(
    "/appointments/{appointment_id}",
    tags=["Appointment Cancellation"]
)
def delete_booking(
    appointment_id: int,
    patient_id: int,
    phone: str,
    db: Session = Depends(get_db)
):
    return cancel(
        db, appointment_id, patient_id, phone
    )
