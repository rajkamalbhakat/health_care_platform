"""
Sign up, log in, log out, and "who am I".

URL prefix: /api/auth  (and /api/me)
"""

import re
import time
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..deps import age_from_dob, audit, current_user
from ..models import Consent, DoctorProfile, LoginSession, PatientProfile, User, now
from ..security import check_password, hash_password, hash_token, new_token

router = APIRouter(tags=["auth"])

INDIAN_MOBILE = re.compile(r"^[6-9]\d{9}$")


# ---------------------------------------------------------------- rate limit
# Allow at most 10 login/sign-up attempts per minute from one IP address.
# (Kept in memory: fine for one server. Use Redis when you run several.)
_attempts: dict[str, list[float]] = defaultdict(list)


def visitor_address(request: Request) -> str:
    """Behind Vercel and Render, the first address in this header is the visitor's."""
    forwarded = request.headers.get("x-forwarded-for")
    if config.BEHIND_PROXY and forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "?"


def rate_limit(request: Request):
    count_attempt(f"{request.url.path}:{visitor_address(request)}")


def count_attempt(key: str):
    """At most 10 attempts a minute for each key."""
    recent = [t for t in _attempts[key] if time.time() - t < 60]
    if len(recent) >= 10:
        raise HTTPException(429, "Too many attempts. Please wait a minute and try again.")
    recent.append(time.time())
    _attempts[key] = recent


# ---------------------------------------------------------------- request bodies
# Pydantic models describe what JSON we expect. FastAPI checks it for us
# and returns a clear error if a field is missing or has the wrong type.


class Consents(BaseModel):
    data_processing: bool = False
    teleconsultation: bool = False
    ai_assessment: bool = False
    image_ai: bool = False


class RegisterBody(BaseModel):
    role: str = "patient"
    name: str
    phone: str
    password: str
    language: str = "en"
    consents: Consents = Consents()
    # patient fields
    dob: str | None = None
    sex: str | None = None
    guardian_name: str | None = None
    id_type: str | None = None
    id_last4: str | None = None
    village: str | None = None
    district: str | None = None
    state: str | None = None
    allergies: str | None = None
    conditions: str | None = None
    # doctor fields
    rmp_number: str | None = None
    council: str | None = None
    qualification: str | None = None
    specialty: str | None = None
    languages: str | None = None
    fee_inr: int | None = None
    followup_fee_inr: int | None = None


class LoginBody(BaseModel):
    phone: str
    password: str


def clean_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:]


def clamp_fee(value: int | None, default: int) -> int:
    if value is None:
        return default
    return max(0, min(5000, int(value)))


def start_session(db: Session, user: User) -> str:
    token = new_token()
    db.add(LoginSession(token_hash=hash_token(token), user_id=user.id, expires_at=now() + timedelta(days=config.SESSION_DAYS)))
    return token


def user_json(user: User) -> dict:
    return {"id": user.id, "role": user.role, "name": user.name, "language": user.language}


# ---------------------------------------------------------------- routes


@router.post("/api/auth/register", status_code=201, dependencies=[Depends(rate_limit)])
def register(body: RegisterBody, db: Session = Depends(get_db)):
    if not config.SIGNUP_OPEN:
        raise HTTPException(403, "Sign-up is closed on this website.")
    role = "doctor" if body.role == "doctor" else "patient"  # nobody can sign up as admin
    name = body.name.strip()
    phone = clean_phone(body.phone)

    # 1. Check the basic fields.
    if len(name) < 2:
        raise HTTPException(400, "Please enter your full name.")
    if not INDIAN_MOBILE.match(phone):
        raise HTTPException(400, "Enter a valid 10-digit Indian mobile number.")
    if len(body.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters.")
    if db.scalars(select(User).where(User.phone == phone)).first():
        raise HTTPException(400, "This mobile number is already registered.")

    # 2. Consent (DPDP Act 2023 + Telemedicine Practice Guidelines 2020).
    if not body.consents.data_processing:
        raise HTTPException(400, "Consent to data processing is needed to use the platform.")
    if role == "patient" and not body.consents.teleconsultation:
        raise HTTPException(400, "Consent to teleconsultation is needed.")

    # 3. Role-specific checks.
    if role == "patient":
        age = age_from_dob(body.dob)
        if age is None or not 0 <= age <= 120:
            raise HTTPException(400, "Enter a valid date of birth.")
        if age < 18 and not (body.guardian_name or "").strip():
            raise HTTPException(400, "Patients under 18 need a parent or guardian name (TPG 2020).")
    else:
        if not (body.rmp_number or "").strip() or not (body.council or "").strip():
            raise HTTPException(400, "Registration number and Medical Council are required.")

    # 4. Save everything.
    user = User(
        role=role, name=name, phone=phone, password_hash=hash_password(body.password),
        language=body.language if body.language in config.LANGUAGES else "en",
    )
    if role == "patient":
        user.patient_profile = PatientProfile(
            dob=body.dob, sex=body.sex, guardian_name=body.guardian_name, id_type=body.id_type,
            id_last4=re.sub(r"\D", "", body.id_last4 or "")[-4:] or None,
            village=body.village, district=body.district, state=body.state,
            allergies=body.allergies or "", conditions=body.conditions or "",
        )
    else:
        user.doctor_profile = DoctorProfile(
            rmp_number=body.rmp_number.strip(), council=body.council.strip(),
            qualification=body.qualification or "MBBS", specialty=body.specialty or "General Medicine",
            languages=body.languages or "English, Hindi",
            fee_inr=clamp_fee(body.fee_inr, 100), followup_fee_inr=clamp_fee(body.followup_fee_inr, 0),
        )
    db.add(user)
    db.flush()  # gives the user an id without finishing the transaction

    for purpose, granted in body.consents.model_dump().items():
        db.add(Consent(user_id=user.id, purpose=purpose, granted=granted, version=config.CONSENT_VERSION))
    audit(db, user.id, "register", role)
    token = start_session(db, user)
    db.commit()
    return {"token": token, "user": user_json(user)}


@router.post("/api/auth/login", dependencies=[Depends(rate_limit)])
def login(body: LoginBody, db: Session = Depends(get_db)):
    # Also count per phone number: a visitor can fake the address header above.
    count_attempt(f"login:{clean_phone(body.phone)}")
    user = db.scalars(select(User).where(User.phone == clean_phone(body.phone))).first()
    if user is None or not check_password(body.password, user.password_hash):
        # Same message either way, so nobody can find out which numbers are registered.
        raise HTTPException(401, "Wrong mobile number or password.")
    token = start_session(db, user)
    audit(db, user.id, "login")
    db.commit()
    return {"token": token, "user": user_json(user)}


@router.post("/api/auth/logout")
def logout(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if authorization and authorization.startswith("Bearer "):
        login_row = db.get(LoginSession, hash_token(authorization.removeprefix("Bearer ")))
        if login_row:
            db.delete(login_row)
            db.commit()
    return {"ok": True}


@router.get("/api/me")
def me(user: User = Depends(current_user)):
    data = user_json(user)
    if user.doctor_profile:
        d = user.doctor_profile
        data["doctor"] = {"rmp_number": d.rmp_number, "council": d.council, "verified": d.verified,
                          "fee_inr": d.fee_inr, "followup_fee_inr": d.followup_fee_inr}
    return data


class LanguageBody(BaseModel):
    language: str


@router.patch("/api/me")
def change_language(body: LanguageBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.language in config.LANGUAGES:
        user.language = body.language
        db.commit()
    return {"ok": True}
