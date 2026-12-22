"""
Everything a patient does:
  - report a health problem ("case") with text, voice and photos
  - see the AI guidance and the tests the doctor approved
  - choose a doctor and book a consultation
  - upload lab reports
  - see their medical history
  - manage privacy: consents, download data, delete account
"""

import base64
import json
from datetime import timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..ai import PATIENT_TEXT, assess_case
from ..db import get_db
from ..deps import age_from_dob, audit, current_user, has_consent, iso, patient_only
from ..models import (
    Attachment, Case, Consent, Consultation, DoctorProfile, Message, Prescription, Slot, TestOrder, User, now,
)
from ..redflags import detect_red_flags
from ..security import check_password, new_room_id

router = APIRouter(tags=["patient"])

PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
VOICE_TYPES = {"audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav", "audio/x-m4a"}


async def read_upload(file: UploadFile, allowed: set[str]) -> tuple[str, bytes]:
    """Check the file type and size, and return (mime type, bytes)."""
    mime = (file.content_type or "").split(";")[0]
    if mime not in allowed:
        raise HTTPException(415, f"File type {mime or 'unknown'} is not allowed.")
    data = await file.read()
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (max 5 MB).")
    return mime, data


# ---------------------------------------------------------------- report a problem


@router.post("/api/cases", status_code=201)
async def create_case(
    symptoms: str = Form(""),
    details: str = Form("{}"),  # JSON text from the guided questions
    language: str = Form("en"),
    photos: list[UploadFile] = File(default=[]),
    voice: UploadFile | None = File(default=None),
    user: User = Depends(patient_only),
    db: Session = Depends(get_db),
):
    symptoms = symptoms[:4000]
    try:
        details = json.loads(details or "{}")
    except json.JSONDecodeError:
        raise HTTPException(400, "Invalid form answers.")
    if language not in config.LANGUAGES:
        language = user.language
    if len(photos) > 4:
        raise HTTPException(400, "At most 4 photos.")
    if not symptoms.strip() and not details.get("areas") and voice is None:
        raise HTTPException(400, "Please describe your problem.")
    if not has_consent(db, user.id, "data_processing"):
        raise HTTPException(403, "You withdrew consent to data processing, so we cannot store new cases.")

    photo_files = [await read_upload(p, PHOTO_TYPES) for p in photos]
    voice_file = await read_upload(voice, VOICE_TYPES) if voice is not None else None

    # STEP 1: the emergency gate. This runs before any AI.
    red_flags = detect_red_flags(symptoms, details.get("red_flags", []))

    case = Case(patient_id=user.id, language=language, symptoms=symptoms, details=details, red_flags=red_flags,
                status="emergency" if red_flags else "ai_ready", triage_level="emergency" if red_flags else None)
    for mime, data in photo_files:
        case.files.append(Attachment(kind="photo", mime=mime, size=len(data), data=data))
    if voice_file:
        case.files.append(Attachment(kind="voice", mime=voice_file[0], size=len(voice_file[1]), data=voice_file[1]))
    db.add(case)
    db.flush()
    audit(db, user.id, "case_emergency" if red_flags else "case_created", f"case:{case.id}")

    # STEP 2: emergency -> stop here. No AI, just emergency instructions.
    if red_flags:
        db.commit()
        return {"case": patient_case_view(case), "emergency": {"red_flags": red_flags, "numbers": config.EMERGENCY_NUMBERS}}

    # STEP 3: AI assessment, only if the patient agreed to it.
    if has_consent(db, user.id, "ai_assessment"):
        profile = user.patient_profile
        earlier = db.scalars(
            select(Case).where(Case.patient_id == user.id, Case.id != case.id).order_by(Case.id.desc()).limit(5)
        ).all()
        history = [f"{c.created_at:%Y-%m-%d}: {c.category or 'uncategorised'} ({c.triage_level or '-'})" for c in earlier]
        # Photos go to the AI only with the separate photo consent.
        images = []
        if has_consent(db, user.id, "image_ai"):
            images = [{"mime": m, "base64": base64.b64encode(d).decode()} for m, d in photo_files]

        result = assess_case(
            symptoms=symptoms, details=details, language=language, history=history, images=images,
            patient={"age": age_from_dob(profile.dob), "sex": profile.sex,
                     "allergies": profile.allergies, "conditions": profile.conditions},
        )
        case.ai = result
        case.ai_source = result["source"]
        case.triage_level = result["triage_level"]
        case.category = result["symptom_category"]

        # The AI can also spot an emergency the keyword gate missed.
        if result["triage_level"] == "emergency":
            case.status = "emergency"
            case.red_flags = [{"id": "ai", "label": s, "matched": "AI second check"} for s in result["emergency_signs"]]

        # Every AI-suggested test waits for a doctor's decision.
        for t in result["suggested_tests"]:
            case.tests.append(TestOrder(name=t["name"], type=t["type"], reason=t["reason"], source="ai", status="pending_review"))

    db.commit()
    emergency = {"red_flags": case.red_flags, "numbers": config.EMERGENCY_NUMBERS} if case.status == "emergency" else None
    return {"case": patient_case_view(case), "emergency": emergency}


def patient_case_view(case: Case) -> dict:
    """
    What the PATIENT is allowed to see. The doctor-only parts of the AI
    answer (case summary, reasoning, photo notes) are left out on purpose.
    """
    ai = case.ai
    assessment = None
    if ai:
        img = ai["image_findings"]
        # .get(..., True): cases saved before this setting existed were shown.
        conditions = ai["possible_conditions"] if ai.get("conditions_shown_to_patient", True) else []
        assessment = {
            "source": ai["source"],
            "patient_message": ai["patient_message"],
            "patient_next_steps": ai["patient_next_steps"],
            "possible_conditions": [{"name": c["name"], "likelihood": c["likelihood"]} for c in conditions],
            "image_observations": img["observations"] if img.get("shown_to_patient") else None,
            "photo_needs_doctor": img["images_provided"] and not img.get("shown_to_patient"),
            "disclaimer": ai["disclaimer"],
        }
    elif case.status != "emergency":
        assessment = advice_without_ai(case)
    return {
        "id": case.id,
        "status": case.status,
        "created_at": iso(case.created_at),
        "symptoms": case.symptoms,
        "details": case.details,
        "red_flags": case.red_flags,
        "triage_level": case.triage_level,
        "category": case.category,
        "assessment": assessment,
        "tests": patient_test_list(case),
        "files": [{"id": f.id, "kind": f.kind, "mime": f.mime, "test_id": f.test_id} for f in case.files],
        "consultations": [
            {"id": k.id, "mode": k.mode, "scheduled_at": iso(k.scheduled_at), "status": k.status,
             "fee_inr": k.fee_inr, "doctor_name": k.doctor.name}
            for k in case.consultations
        ],
    }


def advice_without_ai(case: Case) -> dict:
    """
    For a patient who said no to the AI: the same fixed, translated advice for
    everyone (book a doctor, rest, call 108 if much worse). No AI is involved.
    """
    message, steps = PATIENT_TEXT.get(case.language, PATIENT_TEXT["en"])
    return {
        "source": "none",
        "patient_message": message,
        "patient_next_steps": steps,
        "possible_conditions": [],
        "image_observations": None,
        "photo_needs_doctor": any(f.kind == "photo" for f in case.files),
        "disclaimer": "",
    }


def patient_test_list(case: Case) -> list[dict]:
    """
    The tests a patient may see. The small local AI model is often wrong, so
    its tests stay hidden until a doctor approves them. Its reasons stay hidden
    even then: the doctor explains the test instead.
    """
    tests = []
    for t in case.tests:
        from_local_ai = t.source == "ai" and case.ai_source == "local"
        if t.status == "rejected" or (from_local_ai and t.status == "pending_review"):
            continue
        reason = "" if from_local_ai else t.reason
        tests.append({"id": t.id, "name": t.name, "type": t.type, "reason": reason, "status": t.status, "doctor_note": t.doctor_note})
    return tests


def get_own_case(db: Session, case_id: int, user: User) -> Case:
    case = db.get(Case, case_id)
    # Same "not found" whether it doesn't exist or belongs to someone else,
    # so nobody can discover other people's case numbers.
    if case is None or case.patient_id != user.id:
        raise HTTPException(404, "Case not found.")
    return case


@router.get("/api/cases")
def my_cases(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    cases = db.scalars(select(Case).where(Case.patient_id == user.id).order_by(Case.id.desc())).all()
    return [patient_case_view(c) for c in cases]


@router.get("/api/cases/{case_id}")
def one_case(case_id: int, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    return patient_case_view(get_own_case(db, case_id, user))


# ---------------------------------------------------------------- doctors and booking


def had_recent_consult(db: Session, patient_id: int, doctor_id: int) -> bool:
    """A follow-up = a completed consultation with the same doctor in the last 6 months."""
    return db.scalars(
        select(Consultation).where(
            Consultation.patient_id == patient_id, Consultation.doctor_id == doctor_id,
            Consultation.status == "completed", Consultation.scheduled_at > now() - timedelta(days=183),
        )
    ).first() is not None


@router.get("/api/doctors")
def list_doctors(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Verified doctors with their fees and next free times."""
    profiles = db.scalars(select(DoctorProfile).where(DoctorProfile.verified.is_(True)).order_by(DoctorProfile.fee_inr)).all()
    result = []
    for p in profiles:
        slots = db.scalars(
            select(Slot).where(Slot.doctor_id == p.user_id, Slot.booked.is_(False), Slot.start_at > now())
            .order_by(Slot.start_at).limit(12)
        ).all()
        result.append({
            "id": p.user_id, "name": p.user.name, "qualification": p.qualification, "specialty": p.specialty,
            "languages": p.languages, "fee_inr": p.fee_inr, "followup_fee_inr": p.followup_fee_inr,
            "rmp_number": p.rmp_number, "council": p.council,
            "is_followup": had_recent_consult(db, user.id, p.user_id),
            "slots": [{"id": s.id, "start_at": iso(s.start_at), "minutes": s.minutes} for s in slots],
        })
    return result


class BookingBody(BaseModel):
    case_id: int
    slot_id: int
    mode: str  # chat / audio / video
    consent: bool


@router.post("/api/consultations", status_code=201)
def book_consultation(body: BookingBody, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    if body.mode not in ("chat", "audio", "video"):
        raise HTTPException(400, "Choose chat, audio or video.")
    if not body.consent:
        raise HTTPException(400, "Please confirm consent for this teleconsultation.")
    case = get_own_case(db, body.case_id, user)

    slot = db.get(Slot, body.slot_id)
    if slot is None or slot.booked:
        raise HTTPException(400, "That time is no longer available.")
    doctor = db.get(DoctorProfile, slot.doctor_id)
    if doctor is None or not doctor.verified:
        raise HTTPException(400, "This doctor is not available.")

    followup = had_recent_consult(db, user.id, slot.doctor_id)
    fee = doctor.followup_fee_inr if followup else doctor.fee_inr
    slot.booked = True
    consult = Consultation(
        case_id=case.id, patient_id=user.id, doctor_id=slot.doctor_id, slot_id=slot.id, mode=body.mode,
        scheduled_at=slot.start_at, status="booked", fee_inr=fee, is_followup=followup, room=new_room_id(),
    )
    db.add(consult)
    db.flush()
    # A separate consent record for this exact consultation (TPG 2020).
    db.add(Consent(user_id=user.id, purpose="teleconsultation", granted=True,
                   version=config.CONSENT_VERSION, consultation_id=consult.id))
    case.status = "consult_booked"
    case.assigned_doctor_id = slot.doctor_id
    audit(db, user.id, "consult_booked", f"consultation:{consult.id}")
    db.commit()
    return {"id": consult.id, "fee_inr": fee, "is_followup": followup}


# ---------------------------------------------------------------- lab reports


@router.post("/api/tests/{test_id}/result")
async def upload_report(test_id: int, report: UploadFile = File(...), user: User = Depends(patient_only), db: Session = Depends(get_db)):
    test = db.get(TestOrder, test_id)
    if test is None or test.case.patient_id != user.id:
        raise HTTPException(404, "Test not found.")
    if test.status not in ("approved", "result_uploaded"):
        raise HTTPException(400, "Only tests approved by a doctor can get a report.")
    mime, data = await read_upload(report, PHOTO_TYPES | {"application/pdf"})
    test.case.files.append(Attachment(test_id=test.id, kind="lab_report", mime=mime, size=len(data), data=data))
    test.status = "result_uploaded"
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- medical history


@router.get("/api/history")
def history(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    cases = db.scalars(select(Case).where(Case.patient_id == user.id).order_by(Case.id.desc())).all()
    prescriptions = db.scalars(select(Prescription).where(Prescription.patient_id == user.id).order_by(Prescription.id.desc())).all()
    return {
        "cases": [patient_case_view(c) for c in cases],
        "prescriptions": [{"id": p.id, "case_id": p.case_id, "consultation_id": p.consultation_id, **p.body} for p in prescriptions],
        "reports": [
            {"id": f.id, "case_id": c.id, "test_name": next((t.name for t in c.tests if t.id == f.test_id), ""), "created_at": iso(f.created_at)}
            for c in cases for f in c.files if f.kind == "lab_report"
        ],
    }


# ---------------------------------------------------------------- privacy (DPDP Act 2023)


@router.get("/api/privacy")
def privacy(user: User = Depends(current_user), db: Session = Depends(get_db)):
    log = db.scalars(select(Consent).where(Consent.user_id == user.id).order_by(Consent.id.desc())).all()
    return {
        "purposes": config.CONSENT_PURPOSES,
        "current": {p: has_consent(db, user.id, p) for p in config.CONSENT_PURPOSES},
        "log": [{"purpose": c.purpose, "granted": c.granted, "version": c.version,
                 "consultation_id": c.consultation_id, "created_at": iso(c.created_at)} for c in log],
    }


class ConsentBody(BaseModel):
    purpose: str
    granted: bool


@router.post("/api/privacy/consent")
def change_consent(body: ConsentBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.purpose not in config.CONSENT_PURPOSES:
        raise HTTPException(400, "Unknown purpose.")
    db.add(Consent(user_id=user.id, purpose=body.purpose, granted=body.granted, version=config.CONSENT_VERSION))
    audit(db, user.id, "consent_granted" if body.granted else "consent_withdrawn", body.purpose)
    db.commit()
    return {"ok": True}


@router.get("/api/privacy/export")
def export_my_data(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Right to access: everything we hold about the patient, as one JSON file."""
    p = user.patient_profile
    data = {
        "exported_at": iso(now()),
        "user": {"name": user.name, "phone": user.phone, "language": user.language},
        "profile": {"dob": p.dob, "sex": p.sex, "village": p.village, "district": p.district, "state": p.state,
                    "allergies": p.allergies, "conditions": p.conditions, "guardian_name": p.guardian_name},
        **history(user, db),
        "consents": privacy(user, db)["log"],
    }
    audit(db, user.id, "data_export")
    db.commit()
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="my-health-record.json"'})


class EraseBody(BaseModel):
    password: str


@router.post("/api/privacy/erase")
def erase_account(body: EraseBody, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Right to erasure: delete the account and all its data (cases, photos, chats, prescriptions)."""
    if not check_password(body.password, user.password_hash):
        raise HTTPException(403, "Password is incorrect.")
    # Free any booked time slots so doctors can offer them again.
    for k in db.scalars(select(Consultation).where(Consultation.patient_id == user.id, Consultation.status == "booked")):
        if k.slot_id:
            db.get(Slot, k.slot_id).booked = False
    db.execute(Message.__table__.delete().where(Message.sender_id == user.id))
    user_id = user.id
    db.delete(user)  # cascades remove everything linked to the user
    audit(db, None, "account_erased", f"user:{user_id}")
    db.commit()
    return {"ok": True}
