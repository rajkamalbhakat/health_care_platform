"""
The doctor portal:
  - a queue of cases, most urgent first
  - full case view: symptoms, photos, history and the AI summary
  - approve / change / reject the tests the AI suggested
  - notes, closing a case
  - fees and free time slots
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import age_from_dob, audit, doctor_only, iso, verified_doctor
from ..models import Case, Prescription, Slot, TestOrder, User, now
from .auth import clamp_fee

router = APIRouter(prefix="/api/doctor", tags=["doctor"])

# Lower number = shown first in the queue.
TRIAGE_ORDER = {"emergency": 0, "urgent": 1, "routine": 2, "self_care": 3}
OPEN_STATUSES = ("emergency", "ai_ready", "in_review", "consult_booked")


def get_case_for_doctor(db: Session, case_id: int, doctor: User) -> Case:
    """A doctor can open unassigned cases, or cases assigned to them."""
    case = db.get(Case, case_id)
    if case is None or (case.assigned_doctor_id and case.assigned_doctor_id != doctor.id):
        raise HTTPException(404, "Case not found.")
    return case


@router.get("/queue")
def queue(category: str | None = None, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    cases = db.scalars(
        select(Case).where(
            Case.status.in_(OPEN_STATUSES),
            or_(Case.assigned_doctor_id.is_(None), Case.assigned_doctor_id == doctor.id),
        )
    ).all()
    if category:
        cases = [c for c in cases if c.category == category]

    # Sort: most urgent first; within the same urgency, oldest first.
    cases.sort(key=lambda c: (TRIAGE_ORDER.get(c.triage_level, 2), c.created_at))

    rows = []
    for c in cases:
        p = c.patient.patient_profile
        rows.append({
            "id": c.id, "status": c.status, "triage_level": c.triage_level, "category": c.category,
            "created_at": iso(c.created_at), "ai_source": c.ai_source, "red_flags": c.red_flags,
            "patient_name": c.patient.name, "age": age_from_dob(p.dob), "sex": p.sex,
            "village": p.village, "district": p.district,
            "photos": sum(1 for f in c.files if f.kind == "photo"),
            "pending_tests": sum(1 for t in c.tests if t.status == "pending_review"),
            "mine": c.assigned_doctor_id == doctor.id,
        })
    return rows


@router.get("/cases/{case_id}")
def case_detail(case_id: int, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    case = get_case_for_doctor(db, case_id, doctor)
    patient = case.patient
    p = patient.patient_profile

    earlier_cases = db.scalars(
        select(Case).where(Case.patient_id == patient.id, Case.id != case.id).order_by(Case.id.desc()).limit(10)
    ).all()
    earlier_rx = db.scalars(
        select(Prescription).where(Prescription.patient_id == patient.id).order_by(Prescription.id.desc()).limit(10)
    ).all()

    if case.status == "ai_ready":
        case.status = "in_review"
    audit(db, doctor.id, "case_viewed", f"case:{case.id}")  # every view of health data is logged
    db.commit()

    return {
        "id": case.id, "status": case.status, "created_at": iso(case.created_at), "language": case.language,
        "triage_level": case.triage_level, "category": case.category, "red_flags": case.red_flags,
        "symptoms": case.symptoms, "details": case.details, "ai": case.ai, "ai_source": case.ai_source,
        "doctor_notes": case.doctor_notes,
        "patient": {
            "id": patient.id, "name": patient.name, "phone": patient.phone, "language": patient.language,
            "age": age_from_dob(p.dob), "sex": p.sex, "guardian_name": p.guardian_name,
            "id_type": p.id_type, "id_last4": p.id_last4,
            "location": ", ".join(x for x in (p.village, p.district, p.state) if x),
            "allergies": p.allergies, "conditions": p.conditions,
        },
        "files": [{"id": f.id, "kind": f.kind, "mime": f.mime, "test_id": f.test_id, "created_at": iso(f.created_at)} for f in case.files],
        "tests": [{"id": t.id, "name": t.name, "type": t.type, "reason": t.reason, "source": t.source,
                   "status": t.status, "doctor_note": t.doctor_note} for t in case.tests],
        "consultations": [{"id": k.id, "mode": k.mode, "scheduled_at": iso(k.scheduled_at), "status": k.status,
                           "fee_inr": k.fee_inr, "is_followup": k.is_followup}
                          for k in case.consultations if k.doctor_id == doctor.id],
        "history": {
            "cases": [{"id": c.id, "created_at": iso(c.created_at), "category": c.category,
                       "triage_level": c.triage_level, "status": c.status} for c in earlier_cases],
            "prescriptions": [{"created_at": iso(x.created_at), **x.body} for x in earlier_rx],
        },
    }


class NotesBody(BaseModel):
    notes: str


@router.post("/cases/{case_id}/notes")
def save_notes(case_id: int, body: NotesBody, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    case = get_case_for_doctor(db, case_id, doctor)
    case.doctor_notes = body.notes
    db.commit()
    return {"ok": True}


@router.post("/cases/{case_id}/close")
def close_case(case_id: int, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    case = get_case_for_doctor(db, case_id, doctor)
    case.status = "closed"
    audit(db, doctor.id, "case_closed", f"case:{case.id}")
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- tests


class NewTestBody(BaseModel):
    name: str
    type: str = "lab"
    reason: str = ""


@router.post("/cases/{case_id}/tests", status_code=201)
def add_test(case_id: int, body: NewTestBody, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    """A test the doctor orders directly (approved straight away)."""
    case = get_case_for_doctor(db, case_id, doctor)
    if not body.name.strip():
        raise HTTPException(400, "Test name is required.")
    case.tests.append(TestOrder(name=body.name.strip(), type=body.type, reason=body.reason, source="doctor", status="approved"))
    db.commit()
    return {"ok": True}


class TestDecisionBody(BaseModel):
    action: str  # "approve", "modify" or "reject"
    name: str | None = None  # new name when modifying
    note: str | None = None


@router.post("/tests/{test_id}")
def decide_test(test_id: int, body: TestDecisionBody, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    """Safety rule: AI-suggested tests only go ahead after a doctor approves them."""
    test = db.get(TestOrder, test_id)
    if test is None:
        raise HTTPException(404, "Test not found.")
    get_case_for_doctor(db, test.case_id, doctor)  # checks access
    if body.action not in ("approve", "modify", "reject"):
        raise HTTPException(400, "action must be approve, modify or reject")

    test.status = "rejected" if body.action == "reject" else "approved"
    if body.action == "modify" and (body.name or "").strip():
        test.name = body.name.strip()
    test.doctor_note = body.note
    audit(db, doctor.id, f"test_{body.action}", f"test:{test.id}")
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- profile, fees and slots


@router.get("/profile")
def my_profile(doctor: User = Depends(doctor_only), db: Session = Depends(get_db)):
    d = doctor.doctor_profile
    slots = db.scalars(
        select(Slot).where(Slot.doctor_id == doctor.id, Slot.start_at > now() - timedelta(days=1)).order_by(Slot.start_at)
    ).all()
    return {
        "name": doctor.name, "rmp_number": d.rmp_number, "council": d.council, "qualification": d.qualification,
        "specialty": d.specialty, "languages": d.languages, "fee_inr": d.fee_inr,
        "followup_fee_inr": d.followup_fee_inr, "verified": d.verified,
        "slots": [{"id": s.id, "start_at": iso(s.start_at), "minutes": s.minutes, "booked": s.booked} for s in slots],
    }


class ProfileBody(BaseModel):
    fee_inr: int | None = None
    followup_fee_inr: int | None = None
    languages: str | None = None
    specialty: str | None = None


@router.patch("/profile")
def update_profile(body: ProfileBody, doctor: User = Depends(doctor_only), db: Session = Depends(get_db)):
    d = doctor.doctor_profile
    d.fee_inr = clamp_fee(body.fee_inr, d.fee_inr)
    d.followup_fee_inr = clamp_fee(body.followup_fee_inr, d.followup_fee_inr)
    if body.languages:
        d.languages = body.languages
    if body.specialty:
        d.specialty = body.specialty
    db.commit()
    return {"ok": True}


class SlotsBody(BaseModel):
    start_at: datetime  # e.g. "2026-12-23T10:00:00+05:30"
    count: int = 1  # how many slots in a row
    minutes: int = 15


@router.post("/slots", status_code=201)
def add_slots(body: SlotsBody, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    start = body.start_at
    if start.tzinfo is not None:  # store everything in UTC
        start = start.astimezone(timezone.utc).replace(tzinfo=None)
    if start < now():
        raise HTTPException(400, "Pick a time in the future.")
    minutes = max(5, min(60, body.minutes))
    count = max(1, min(24, body.count))
    for i in range(count):
        db.add(Slot(doctor_id=doctor.id, start_at=start + timedelta(minutes=i * minutes), minutes=minutes))
    db.commit()
    return {"ok": True, "created": count}


@router.delete("/slots/{slot_id}")
def delete_slot(slot_id: int, doctor: User = Depends(verified_doctor), db: Session = Depends(get_db)):
    slot = db.get(Slot, slot_id)
    if slot is None or slot.doctor_id != doctor.id or slot.booked:
        raise HTTPException(400, "Slot not found or already booked.")
    db.delete(slot)
    db.commit()
    return {"ok": True}
