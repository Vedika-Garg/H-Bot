"""Doctor directory and recurring schedules transcribed from handbook pp. 4–5."""
from datetime import time
from sqlalchemy import select
from backend.db import Base,engine,Session
from backend.models import Department,Doctor,Schedule
# name, department, qualification, experience, fee, weekday specification, time ranges
# Monday=0, Sunday=6; emergency rotational doctor excluded from routine OPD slots.
DOCTORS=[
 ('Dr. Anil Kumar Joshi','Cardiology','MD, DM (Cardiology)',24,900,[0,1,2,3,4,5],[(10,0,14,0)]),
 ('Dr. Meera Bisht','Cardiology','MD, DNB (Cardiology)',14,800,[0,2,4],[(15,0,18,0)]),
 ('Dr. Rajeev Sharma','Cardiothoracic Surgery','MS, MCh',21,1000,[1,3,5],[(11,0,13,0)]),
 ('Dr. Sunita Negi','Neurology','MD, DM (Neurology)',17,900,[0,1,2,3,4],[(11,0,15,0)]),
 ('Dr. Vikram Singh Panwar','Neurosurgery','MS, MCh (Neurosurgery)',19,1000,[1,3,5],[(14,0,17,0)]),
 ('Dr. Pankaj Rawat','Orthopaedics & Joint Replacement','MS (Ortho), Fellowship Joint Replacement',16,700,[0,1,2,3,4,5],[(9,30,13,30)]),
 ('Dr. Nidhi Agarwal','Orthopaedics & Joint Replacement','MS, FRCS (Sports Medicine)',11,700,[0,2,4],[(16,0,19,0)]),
 ('Dr. Kavita Pundir','Obstetrics & Gynaecology','MD, DGO',20,700,[0,1,2,3,4,5],[(10,0,14,0)]),
 ('Dr. Shalini Verma','Obstetrics & Gynaecology','MD, Fellowship Reproductive Medicine',13,800,[0,1,2,3,4],[(15,0,18,0)]),
 ('Dr. Arvind Thapliyal','Paediatrics & Neonatology','MD (Paediatrics)',18,600,[0,1,2,3,4,5],[(9,0,13,0),(17,0,19,0)]),
 ('Dr. Rhea Kapoor','Paediatrics & Neonatology','MD, DM (Neonatology)',12,700,[0,2,4],[(11,0,14,0)]),
 ('Dr. Sandeep Chauhan','Gastroenterology','MD, DM (Gastro)',15,850,[0,1,2,3,4,5],[(10,0,13,0)]),
 ('Dr. Poonam Saklani','Nephrology & Urology','MD, DM (Nephrology)',16,800,[1,3,5],[(10,0,14,0)]),
 ('Dr. Harsh Vardhan Gupta','Nephrology & Urology','MS, MCh (Urology)',14,800,[0,2,4],[(14,0,17,0)]),
 ('Dr. Naveen Bhatt','Pulmonology & Critical Care','MD, DM',15,750,[0,1,2,3,4],[(10,0,13,0)]),
 ('Dr. Ritu Mehra','Oncology (Medical & Surgical)','MD, DM (Oncology)',13,1000,[0,1,3],[(11,0,15,0)]),
 ('Dr. Abhishek Dobhal','Oncology (Medical & Surgical)','MS, MCh (Oncology)',12,1000,[2,4,5],[(11,0,14,0)]),
 ('Dr. Farah Siddiqui','ENT & Head-Neck Surgery','MS (ENT), DNB',12,600,[0,1,2,3,4,5],[(10,0,14,0)]),
 ('Dr. Manoj Kandari','Ophthalmology','MS (Ophthalmology), FRCS',22,600,[0,1,2,3,4,5],[(9,0,13,0)]),
 ('Dr. Ananya Rautela','Dermatology & Cosmetology','MD (Dermatology), DNB',9,650,[0,1,2,3,4,5],[(12,0,16,0)]),
 ('Dr. Siddharth Menon','Psychiatry & Psychology','MD (Psychiatry)',14,800,[0,1,2,3,4],[(14,0,18,0)]),
 ('Dr. Priyanka Dhyani','Psychiatry & Psychology','M.Phil, RCI Licensed',8,600,[0,1,2,3,4,5],[(10,0,17,0)]),
 ('Dr. Tarun Bajaj','Dental & Maxillofacial','MDS',12,500,[0,1,2,3,4,5],[(10,0,18,0)]),
 ('Dr. Isha Khanna','Endocrinology & Diabetology','MD, DM (Endocrinology)',11,850,[1,3,5],[(15,0,18,0)]),
 ('Dr. Lokesh Rana','General Medicine','MD (Medicine)',20,500,[0,1,2,3,4,5],[(9,0,17,0)]),
 ('Dr. Smita Joshi','General Medicine','MD, Fellowship Geriatrics',10,500,[0,1,2,3,4,5],[(10,0,16,0)]),
 ('Dr. Rohit Pal','Physiotherapy & Rehabilitation','MPT (Neuro)',9,400,[0,1,2,3,4,5],[(8,0,17,0)]),
 ('Dr. Kunal Arora','Emergency & Trauma','MD, FEM',10,0,[],[]),
]
DEPARTMENTS=['General Medicine','Cardiology','Cardiothoracic Surgery','Neurology','Neurosurgery','Orthopaedics & Joint Replacement','Obstetrics & Gynaecology','Paediatrics & Neonatology','Gastroenterology','Nephrology & Urology','Pulmonology & Critical Care','Oncology (Medical & Surgical)','ENT & Head-Neck Surgery','Ophthalmology','Dermatology & Cosmetology','Psychiatry & Psychology','Dental & Maxillofacial','Endocrinology & Diabetology','Physiotherapy & Rehabilitation','Emergency & Trauma']
def seed():
 Base.metadata.create_all(engine)
 with Session() as db:
  for name in DEPARTMENTS:
   if not db.scalar(select(Department).where(Department.name==name)):db.add(Department(name=name))
  db.commit()
  for name,department,qualification,experience,fee,days,periods in DOCTORS:
   doctor=db.scalar(select(Doctor).where(Doctor.name==name))
   if not doctor:
    dept=db.scalar(select(Department).where(Department.name==department))
    doctor=Doctor(name=name,department_id=dept.id,qualification=qualification,experience=experience,fee=fee)
    db.add(doctor);db.flush()
   for day in days:
    for sh,sm,eh,em in periods:
     start,end=time(sh,sm),time(eh,em)
     exists=db.scalar(select(Schedule.id).where(Schedule.doctor_id==doctor.id,Schedule.weekday==day,Schedule.start==start,Schedule.end==end))
     if not exists:db.add(Schedule(doctor_id=doctor.id,weekday=day,start=start,end=end))
  db.commit()
 from backend.service import make_slots
 with Session() as db:print('Created slots:',make_slots(db,30))
 print('Seeded',len(DOCTORS),'doctors from handbook.')
if __name__=='__main__':seed()
