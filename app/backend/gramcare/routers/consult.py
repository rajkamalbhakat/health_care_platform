"""
Consultations, used by both patients and doctors:
  - list and open consultations
  - chat messages
  - video / audio call link (Jitsi Meet, free and open source)
  - prescriptions (doctor only, with the TPG 2020 rules)
  - finishing or cancelling
  - opening encrypted files (photos, voice notes, reports)
"""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import age_from_dob, audit, current_user, iso
from ..drugs import DRUG_BY_ID, DRUGS, TEMPLATES, check_prescription_rules
from ..models import Attachment, Consultation, Message, Prescription, Slot, User, now

router = APIRouter(tags=["consultations"])


def get_consultation(db: Session, consult_id: int, user: User) -> Consultation:
    """Only the patient and the doctor of a consultation can open it."""
    k = db.get(Consultation, consult_id)
    if k is None or user.id not in (k.patient_id, k.doctor_id):
        raise HTTPException(404, "Consultation not found.")
    if user.role == "doctor" and not user.doctor_profile.verified:
        raise HTTPException(403, "Doctor not verified.")
    return k


@router.get("/api/consultations")
def my_consultations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    column = Consultation.doctor_id if user.role == "doctor" else Consultation.patient_id
    rows = db.scalars(select(Consultation).where(column == user.id).order_by(Consultation.scheduled_at)).all()
    rows.sort(key=lambda k: k.status != "booked")  # upcoming first
    return [{
        "id": k.id, "case_id": k.case_id, "mode": k.mode, "scheduled_at": iso(k.scheduled_at), "status": k.status,
        "fee_inr": k.fee_inr, "is_followup": k.is_followup, "followup_due": iso(k.followup_due),
        "patient_name": k.patient.name, "doctor_name": k.doctor.name,
        "triage_level": k.case.triage_level, "category": k.case.category, "has_prescription": bool(k.prescriptions),
    } for k in rows]


@router.get("/api/consultations/{consult_id}")
def open_consultation(consult_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    k = get_consultation(db, consult_id, user)
    d = k.doctor.doctor_profile
    call_url = None
    if k.mode != "chat":
        call_url = f"https://meet.jit.si/{k.room}"
        if k.mode == "audio":
            call_url += "#config.startWithVideoMuted=true"  # audio-only saves data on slow networks
    return {
        "id": k.id, "case_id": k.case_id, "mode": k.mode, "scheduled_at": iso(k.scheduled_at), "status": k.status,
        "fee_inr": k.fee_inr, "is_followup": k.is_followup, "followup_due": iso(k.followup_due),
        "patient_name": k.patient.name, "doctor_name": k.doctor.name,
        "doctor": {"qualification": d.qualification, "specialty": d.specialty, "rmp_number": d.rmp_number, "council": d.council},
        "call_url": call_url,
        "messages": [{"id": m.id, "mine": m.sender_id == user.id,
                      "sender": k.doctor.name if m.sender_id == k.doctor_id else k.patient.name,
                      "body": m.body, "created_at": iso(m.created_at)} for m in k.messages],
        "prescriptions": [{"id": p.id, **p.body} for p in k.prescriptions],
    }


class MessageBody(BaseModel):
    body: str


@router.post("/api/consultations/{consult_id}/messages", status_code=201)
def send_message(consult_id: int, body: MessageBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    k = get_consultation(db, consult_id, user)
    text = body.body.strip()[:2000]
    if not text:
        raise HTTPException(400, "Message is empty.")
    if k.status == "cancelled":
        raise HTTPException(400, "This consultation was cancelled.")
    db.add(Message(consultation_id=k.id, sender_id=user.id, body=text))
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- prescriptions


class RxItem(BaseModel):
    drug_id: str
    dose: str = ""
    frequency: str = ""
    duration: str = ""
    instructions: str = ""


class PrescriptionBody(BaseModel):
    diagnosis: str
    items: list[RxItem]
    advice: str = ""
    followup_days: int = 0


@router.post("/api/consultations/{consult_id}/prescription", status_code=201)
def write_prescription(consult_id: int, body: PrescriptionBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    k = get_consultation(db, consult_id, user)
    # Safety rule: only the registered doctor of this consultation can prescribe.
    if user.id != k.doctor_id:
        raise HTTPException(403, "Only the consulting doctor can write a prescription.")
    if k.status == "cancelled":
        raise HTTPException(400, "This consultation was cancelled.")
    if not body.diagnosis.strip():
        raise HTTPException(400, "Enter a provisional diagnosis.")

    items = [i.model_dump() for i in body.items]
    problems = check_prescription_rules(items, mode=k.mode, is_followup=k.is_followup)
    if problems:
        raise HTTPException(422, {"error": "This prescription breaks the telemedicine rules.", "problems": problems})

    d = k.doctor.doctor_profile
    p = k.patient.patient_profile
    followup_days = max(0, min(180, body.followup_days))
    # Everything a valid prescription must show, as listed in TPG 2020.
    rx = {
        "doctor": {"name": k.doctor.name, "qualification": d.qualification, "specialty": d.specialty,
                   "rmp_number": d.rmp_number, "council": d.council},
        "patient": {"name": k.patient.name, "age": age_from_dob(p.dob), "sex": p.sex,
                    "guardian_name": p.guardian_name, "id_type": p.id_type, "id_last4": p.id_last4},
        "date": iso(now()),
        "consult_mode": k.mode,
        "is_followup": k.is_followup,
        "diagnosis": body.diagnosis.strip(),
        "items": [{**i, "name": DRUG_BY_ID[i["drug_id"]]["name"], "list": DRUG_BY_ID[i["drug_id"]]["list"]} for i in items],
        "investigations": [t.name for t in k.case.tests if t.status in ("approved", "result_uploaded")],
        "advice": body.advice.strip(),
        "followup_days": followup_days,
        "footer": "Issued by teleconsultation as per the Telemedicine Practice Guidelines 2020.",
    }
    prescription = Prescription(consultation_id=k.id, case_id=k.case_id, patient_id=k.patient_id, doctor_id=user.id, body=rx)
    db.add(prescription)
    if followup_days:
        k.followup_due = now() + timedelta(days=followup_days)
    audit(db, user.id, "prescription_issued", f"consultation:{k.id}")
    db.commit()
    return {"id": prescription.id, **rx}


class StatusBody(BaseModel):
    status: str  # "completed" or "cancelled"


@router.post("/api/consultations/{consult_id}/status")
def change_status(consult_id: int, body: StatusBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    k = get_consultation(db, consult_id, user)
    if body.status not in ("completed", "cancelled"):
        raise HTTPException(400, "Invalid status.")
    if body.status == "completed" and user.role != "doctor":
        raise HTTPException(403, "Only the doctor can complete a consultation.")
    if k.status != "booked":
        raise HTTPException(400, f"This consultation is already {k.status}.")

    k.status = body.status
    if body.status == "cancelled":
        if k.slot_id:
            db.get(Slot, k.slot_id).booked = False  # free the time again
        if k.case.status == "consult_booked":
            k.case.status = "ai_ready"
            k.case.assigned_doctor_id = None
    else:
        k.case.status = "closed"
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- files


@router.get("/api/files/{file_id}")
def open_file(file_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    f = db.get(Attachment, file_id)
    if f is None:
        raise HTTPException(404, "File not found.")
    case = f.case
    is_owner = case.patient_id == user.id
    is_doctor = (
        user.role == "doctor" and user.doctor_profile.verified
        and (case.assigned_doctor_id is None or case.assigned_doctor_id == user.id)
    )
    if not (is_owner or is_doctor):
        raise HTTPException(404, "File not found.")
    if is_doctor:
        audit(db, user.id, "file_viewed", f"file:{f.id}")
        db.commit()
    return Response(f.data, media_type=f.mime, headers={"Cache-Control": "private, max-age=3600",
                                                        "Content-Security-Policy": "default-src 'none'"})


@router.get("/api/drugs")
def drug_list(user: User = Depends(current_user)):
    return DRUGS


@router.get("/api/rx-templates")
def rx_templates(user: User = Depends(current_user)):
    return TEMPLATES
