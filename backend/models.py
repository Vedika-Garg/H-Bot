from datetime import datetime,date,time, timezone
from sqlalchemy import Integer,String,ForeignKey,Date,Time,DateTime,UniqueConstraint,Index, text
from sqlalchemy.orm import Mapped,mapped_column
from backend.db import Base
class Patient(Base):
 __tablename__='patients'
 id:Mapped[int]=mapped_column(primary_key=True)
 name:Mapped[str]=mapped_column(String(120))
 age:Mapped[int]=mapped_column(Integer)
 phone:Mapped[str]=mapped_column(String(20))
class Department(Base):
 __tablename__='departments'
 id:Mapped[int]=mapped_column(primary_key=True)
 name:Mapped[str]=mapped_column(String(120),unique=True)
 description:Mapped[str]=mapped_column(String(500),default='')
class Doctor(Base):
 __tablename__='doctors'
 id:Mapped[int]=mapped_column(primary_key=True)
 name:Mapped[str]=mapped_column(String(120),unique=True)
 department_id:Mapped[int]=mapped_column(ForeignKey('departments.id'))
 qualification:Mapped[str]=mapped_column(String(200),default='')
 experience:Mapped[int]=mapped_column(default=0)
 phone:Mapped[str]=mapped_column(String(20),default='')
 fee:Mapped[int]=mapped_column(default=0)
class Schedule(Base):
 __tablename__='schedules'
 __table_args__=(UniqueConstraint('doctor_id','weekday','start','end'),)
 id:Mapped[int]=mapped_column(primary_key=True)
 doctor_id:Mapped[int]=mapped_column(ForeignKey('doctors.id'))
 weekday:Mapped[int]=mapped_column(Integer)
 start:Mapped[time]=mapped_column(Time)
 end:Mapped[time]=mapped_column(Time)
class Slot(Base):
 __tablename__='slots'
 __table_args__=(UniqueConstraint('doctor_id','day','start'),Index('ix_slots_lookup','doctor_id','day','status'))
 id:Mapped[int]=mapped_column(primary_key=True)
 doctor_id:Mapped[int]=mapped_column(ForeignKey('doctors.id'))
 day:Mapped[date]=mapped_column(Date)
 start:Mapped[time]=mapped_column(Time)
 end:Mapped[time]=mapped_column(Time)
 status:Mapped[str]=mapped_column(String(16),default='available')
class Appointment(Base):
    __tablename__ = "appointments"

    __table_args__ = (
        Index(
            "uq_active_appointment_slot",
            "slot_id",
            unique=True,
            postgresql_where=text("status = 'booked'")
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id")
    )

    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctors.id")
    )

    slot_id: Mapped[int] = mapped_column(
        ForeignKey("slots.id")
    )

    status: Mapped[str] = mapped_column(
        String(16),
        default="booked"
    )

    reason: Mapped[str] = mapped_column(
        String(500),
        default=""
    )

    created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    default=lambda: datetime.now(timezone.utc)
    )
