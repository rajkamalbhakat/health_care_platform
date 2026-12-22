"""
Shared helpers used by the routers: who is logged in, role checks,
consent checks, audit logging and age calculation.

In FastAPI, a "dependency" is a function you list in a route with Depends(...).
FastAPI runs it first and passes its result into the route. If it raises an
HTTPException, the route never runs. That is how we protect pages.
"""

from datetime import date, datetime

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .models import AuditLog, Consent, LoginSession, User, now
from .security import hash_token


def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    """Read the 'Authorization: Bearer <token>' header and return the logged-in user."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please sign in.")
    token = authorization.removeprefix("Bearer ")
    login = db.get(LoginSession, hash_token(token))
    if login is None or login.expires_at < now():
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    user = db.get(User, login.user_id)
    if user is None:
        raise HTTPException(401, "Please sign in.")
    return user


def patient_only(user: User = Depends(current_user)) -> User:
    if user.role != "patient":
        raise HTTPException(403, "Only patients can do this.")
    return user


def doctor_only(user: User = Depends(current_user)) -> User:
    """Any doctor account, verified or not (used for profile settings)."""
    if user.role != "doctor":
        raise HTTPException(403, "Only doctors can do this.")
    return user


def verified_doctor(user: User = Depends(doctor_only)) -> User:
    """A doctor whose RMP registration was checked by an admin. Needed to see patients."""
    if not user.doctor_profile or not user.doctor_profile.verified:
        raise HTTPException(403, "Your RMP registration is waiting for verification by the platform team.")
    return user


def admin_only(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Only admins can do this.")
    return user


def has_consent(db: Session, user_id: int, purpose: str) -> bool:
    """True if the person's LATEST general consent for this purpose is 'granted'."""
    latest = db.scalars(
        select(Consent)
        .where(Consent.user_id == user_id, Consent.purpose == purpose, Consent.consultation_id.is_(None))
        .order_by(Consent.id.desc())
        .limit(1)
    ).first()
    return bool(latest and latest.granted)


def audit(db: Session, user_id: int | None, action: str, target: str | None = None):
    """Write one line to the audit log. The caller commits."""
    db.add(AuditLog(user_id=user_id, action=action, target=target))


def age_from_dob(dob: str | None) -> int | None:
    """'1984-03-12' -> 42 (or None if the date is missing or invalid)."""
    try:
        born = date.fromisoformat(dob)
    except (TypeError, ValueError):
        return None
    today = date.today()
    had_birthday = (today.month, today.day) >= (born.month, born.day)
    return today.year - born.year - (0 if had_birthday else 1)


def iso(dt: datetime | None) -> str | None:
    """Dates are stored in UTC without a timezone. Send them with a 'Z' so browsers convert to local time."""
    return None if dt is None else dt.isoformat(timespec="seconds") + "Z"
