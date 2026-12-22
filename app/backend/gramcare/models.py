"""
Database tables.

Each class below is one table. Each `Mapped[...] = mapped_column(...)` line
is one column. Relationships (like "a case has many tests") use ForeignKey.

Columns whose type starts with `Encrypted...` are encrypted automatically
when saved and decrypted when read (see the three classes right below).
"""

import json
from datetime import datetime, timezone

from sqlalchemy import ForeignKey, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .db import Base
from .security import decrypt_bytes, encrypt_bytes


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ------------------------------------------------- automatically encrypted columns


class EncryptedText(TypeDecorator):
    """A text column that is stored encrypted."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value, dialect):  # Python -> database
        return None if value is None else encrypt_bytes(value.encode("utf-8"))

    def process_result_value(self, value, dialect):  # database -> Python
        return None if value is None else decrypt_bytes(value).decode("utf-8")


class EncryptedJSON(TypeDecorator):
    """A dict/list column that is stored as encrypted JSON."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt_bytes(json.dumps(value, ensure_ascii=False).encode("utf-8"))

    def process_result_value(self, value, dialect):
        return None if value is None else json.loads(decrypt_bytes(value))


class EncryptedBytes(TypeDecorator):
    """A file (photo, voice note, PDF) stored encrypted."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt_bytes(value)

    def process_result_value(self, value, dialect):
        return None if value is None else decrypt_bytes(value)


# ----------------------------------------------------------------- people


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(10))  # "patient", "doctor" or "admin"
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(10), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    language: Mapped[str] = mapped_column(String(2), default="en")
    created_at: Mapped[datetime] = mapped_column(default=now)

    # cascade="all, delete-orphan": deleting the user deletes these too (right to erasure).
    patient_profile: Mapped["PatientProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan")
    doctor_profile: Mapped["DoctorProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan")
    sessions: Mapped[list["LoginSession"]] = relationship(cascade="all, delete-orphan")
    consents: Mapped[list["Consent"]] = relationship(cascade="all, delete-orphan")
    cases: Mapped[list["Case"]] = relationship(back_populates="patient", cascade="all, delete-orphan", foreign_keys="Case.patient_id")


class LoginSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime]


class PatientProfile(Base):
    __tablename__ = "patient_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    dob: Mapped[str] = mapped_column(String(10))  # "YYYY-MM-DD"
    sex: Mapped[str | None] = mapped_column(String(10))
    id_type: Mapped[str | None] = mapped_column(String(20))  # e.g. "Aadhaar"
    id_last4: Mapped[str | None] = mapped_column(String(4))  # only the last 4 digits (data minimisation)
    guardian_name: Mapped[str | None] = mapped_column(String(100))  # required if under 18
    village: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))
    allergies: Mapped[str | None] = mapped_column(EncryptedText)
    conditions: Mapped[str | None] = mapped_column(EncryptedText)
    user: Mapped[User] = relationship(back_populates="patient_profile")


class DoctorProfile(Base):
    __tablename__ = "doctor_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    rmp_number: Mapped[str] = mapped_column(String(50))  # Registered Medical Practitioner number
    council: Mapped[str] = mapped_column(String(100))  # NMC or State Medical Council
    qualification: Mapped[str] = mapped_column(String(100), default="MBBS")
    specialty: Mapped[str] = mapped_column(String(100), default="General Medicine")
    languages: Mapped[str] = mapped_column(String(200), default="English, Hindi")
    fee_inr: Mapped[int] = mapped_column(default=100)
    followup_fee_inr: Mapped[int] = mapped_column(default=0)
    verified: Mapped[bool] = mapped_column(default=False)  # set by an admin after checking the registry
    verified_at: Mapped[datetime | None]
    user: Mapped[User] = relationship(back_populates="doctor_profile")


class Consent(Base):
    """One row each time someone gives or withdraws consent. Never edited, only added."""

    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(30))  # a key of config.CONSENT_PURPOSES
    granted: Mapped[bool]
    version: Mapped[str] = mapped_column(String(20))
    consultation_id: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(default=now)


# ----------------------------------------------------------------- care


class Case(Base):
    """One health problem reported by a patient."""

    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # emergency -> ai_ready -> in_review -> consult_booked -> closed
    status: Mapped[str] = mapped_column(String(20))
    language: Mapped[str] = mapped_column(String(2))
    symptoms: Mapped[str | None] = mapped_column(EncryptedText)  # free text in any language
    details: Mapped[dict | None] = mapped_column(EncryptedJSON)  # answers from the guided questions
    red_flags: Mapped[list] = mapped_column(EncryptedJSON, default=list)
    triage_level: Mapped[str | None] = mapped_column(String(10))  # emergency / urgent / routine / self_care
    category: Mapped[str | None] = mapped_column(String(30))
    ai: Mapped[dict | None] = mapped_column(EncryptedJSON)  # the full AI assessment
    ai_source: Mapped[str | None] = mapped_column(String(10))  # "claude", "local" or "rules"
    doctor_notes: Mapped[str | None] = mapped_column(EncryptedText)
    assigned_doctor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=now)

    patient: Mapped[User] = relationship(back_populates="cases", foreign_keys=[patient_id])
    tests: Mapped[list["TestOrder"]] = relationship(back_populates="case", cascade="all, delete-orphan", order_by="TestOrder.id")
    files: Mapped[list["Attachment"]] = relationship(back_populates="case", cascade="all, delete-orphan", order_by="Attachment.id")
    consultations: Mapped[list["Consultation"]] = relationship(back_populates="case", cascade="all, delete-orphan")


class Attachment(Base):
    """A photo, voice note or lab report. The file itself is encrypted."""

    __tablename__ = "attachments"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    test_id: Mapped[int | None] = mapped_column(ForeignKey("test_orders.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))  # "photo", "voice", "lab_report"
    mime: Mapped[str] = mapped_column(String(50))  # e.g. "image/jpeg"
    size: Mapped[int]
    data: Mapped[bytes] = mapped_column(EncryptedBytes)
    created_at: Mapped[datetime] = mapped_column(default=now)
    case: Mapped[Case] = relationship(back_populates="files")


class TestOrder(Base):
    """A diagnostic test. AI suggestions start as "pending_review" until a doctor decides."""

    __tablename__ = "test_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(10), default="lab")  # lab / imaging / other
    reason: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(10))  # "ai" or "doctor"
    status: Mapped[str] = mapped_column(String(20))  # pending_review / approved / rejected / result_uploaded
    doctor_note: Mapped[str | None] = mapped_column(Text)
    case: Mapped[Case] = relationship(back_populates="tests")


class Slot(Base):
    """A time when a doctor is free for a consultation."""

    __tablename__ = "slots"
    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    start_at: Mapped[datetime]
    minutes: Mapped[int] = mapped_column(default=15)
    booked: Mapped[bool] = mapped_column(default=False)


class Consultation(Base):
    __tablename__ = "consultations"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    slot_id: Mapped[int | None] = mapped_column(ForeignKey("slots.id"))
    mode: Mapped[str] = mapped_column(String(5))  # chat / audio / video
    scheduled_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(String(10))  # booked / completed / cancelled
    fee_inr: Mapped[int]
    is_followup: Mapped[bool] = mapped_column(default=False)
    room: Mapped[str] = mapped_column(String(30))  # video-call room name
    followup_due: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=now)

    case: Mapped[Case] = relationship(back_populates="consultations")
    patient: Mapped[User] = relationship(foreign_keys=[patient_id])
    doctor: Mapped[User] = relationship(foreign_keys=[doctor_id])
    messages: Mapped[list["Message"]] = relationship(cascade="all, delete-orphan", order_by="Message.id")
    prescriptions: Mapped[list["Prescription"]] = relationship(cascade="all, delete-orphan", order_by="Prescription.id")


class Message(Base):
    """One chat message inside a consultation."""

    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey("consultations.id", ondelete="CASCADE"))
    sender_id: Mapped[int]
    body: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Prescription(Base):
    __tablename__ = "prescriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey("consultations.id", ondelete="CASCADE"))
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    doctor_id: Mapped[int]
    body: Mapped[dict] = mapped_column(EncryptedJSON)  # the full printed prescription
    created_at: Mapped[datetime] = mapped_column(default=now)


class AuditLog(Base):
    """Who did what, and when. Used for security reviews."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None]
    action: Mapped[str] = mapped_column(String(40))
    target: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(default=now)
