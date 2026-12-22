"""
Admin (platform team):
  - verify doctors' RMP registration (NMC Act 2019) before they can see patients
  - read the audit log
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import admin_only, audit, iso
from ..models import AuditLog, DoctorProfile, User, now

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/doctors")
def all_doctors(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    profiles = db.scalars(select(DoctorProfile).order_by(DoctorProfile.verified)).all()
    return [{
        "id": d.user_id, "name": d.user.name, "phone": d.user.phone, "created_at": iso(d.user.created_at),
        "rmp_number": d.rmp_number, "council": d.council, "qualification": d.qualification,
        "specialty": d.specialty, "verified": d.verified, "verified_at": iso(d.verified_at),
    } for d in profiles]


class VerifyBody(BaseModel):
    verified: bool = True


@router.post("/doctors/{doctor_id}/verify")
def verify_doctor(doctor_id: int, body: VerifyBody, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    d = db.get(DoctorProfile, doctor_id)
    if d is None:
        raise HTTPException(404, "Doctor not found.")
    d.verified = body.verified
    d.verified_at = now() if body.verified else None
    audit(db, admin.id, "doctor_verified" if body.verified else "doctor_unverified", f"user:{doctor_id}")
    db.commit()
    return {"ok": True}


@router.get("/audit")
def audit_log(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(200)).all()
    return [{"id": r.id, "user_id": r.user_id, "action": r.action, "target": r.target, "created_at": iso(r.created_at)} for r in rows]
