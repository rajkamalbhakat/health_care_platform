"""
Accounts created when the app starts:
  - demo accounts (turn off with SEED_DEMO=0). They are listed in the README.
  - the first admin of the official site, from ADMIN_PHONE and ADMIN_PASSWORD.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .models import Consent, DoctorProfile, PatientProfile, Slot, User, now
from .security import hash_password

DEMO_ADMIN = {"phone": "9000000001", "password": "admin-demo-123", "name": "Platform Admin"}
DEMO_DOCTORS = [
    {"phone": "9000000002", "password": "doctor-demo-123", "name": "Dr. Ananya Rao", "rmp": "KMC-123456",
     "council": "Karnataka Medical Council", "specialty": "General Medicine", "languages": "English, Hindi, Telugu", "fee": 99, "followup_fee": 0},
    {"phone": "9000000003", "password": "doctor-demo-123", "name": "Dr. Imran Sheikh", "rmp": "WBMC-654321",
     "council": "West Bengal Medical Council", "specialty": "Dermatology", "languages": "English, Hindi, Bengali", "fee": 149, "followup_fee": 49},
]
DEMO_PATIENT = {"phone": "9000000004", "password": "patient-demo-123", "name": "Lakshmi Devi"}


def demo_password(account: dict) -> str:
    """Online we use the private DEMO_PASSWORD, on your laptop the one above."""
    return config.DEMO_PASSWORD if config.PUBLIC_DEMO else account["password"]


def next_morning_utc() -> datetime:
    """Tomorrow 10:00 India time (= 04:30 UTC)."""
    tomorrow = datetime.now(timezone.utc) + timedelta(days=1)
    return tomorrow.replace(hour=4, minute=30, second=0, microsecond=0, tzinfo=None)


def create_first_admin(db: Session):
    """The official site has no public way to become an admin, so we make the first one here."""
    if db.scalars(select(User).where(User.role == "admin")).first():
        return  # already done
    db.add(User(role="admin", name="Admin", phone=config.ADMIN_PHONE, password_hash=hash_password(config.ADMIN_PASSWORD)))
    db.commit()
    print("[seed] First admin account created.")


def seed_demo(db: Session):
    if db.scalars(select(User).where(User.phone == DEMO_ADMIN["phone"])).first():
        return  # already done

    db.add(User(role="admin", name=DEMO_ADMIN["name"], phone=DEMO_ADMIN["phone"], password_hash=hash_password(demo_password(DEMO_ADMIN))))

    for d in DEMO_DOCTORS:
        doctor = User(role="doctor", name=d["name"], phone=d["phone"], password_hash=hash_password(demo_password(d)))
        doctor.doctor_profile = DoctorProfile(
            rmp_number=d["rmp"], council=d["council"], qualification="MBBS, MD", specialty=d["specialty"],
            languages=d["languages"], fee_inr=d["fee"], followup_fee_inr=d["followup_fee"], verified=True, verified_at=now(),
        )
        db.add(doctor)
        db.flush()
        for i in range(8):  # eight 15-minute slots, every 30 minutes, from tomorrow 10:00
            db.add(Slot(doctor_id=doctor.id, start_at=next_morning_utc() + timedelta(minutes=30 * i)))

    patient = User(role="patient", name=DEMO_PATIENT["name"], phone=DEMO_PATIENT["phone"],
                   password_hash=hash_password(demo_password(DEMO_PATIENT)), language="hi")
    patient.patient_profile = PatientProfile(
        dob="1984-03-12", sex="female", id_type="Aadhaar", id_last4="4321",
        village="Kothapalli", district="Anantapur", state="Andhra Pradesh",
        allergies="Sulfa drugs", conditions="High blood pressure (diagnosed 2022 at the district hospital)",
    )
    db.add(patient)
    db.flush()
    for purpose in config.CONSENT_PURPOSES:
        db.add(Consent(user_id=patient.id, purpose=purpose, granted=True, version=config.CONSENT_VERSION))

    db.commit()
    print("[seed] Demo accounts created (see README).")
