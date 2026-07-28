"""Domain models for cross-border payment journey intelligence."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    ENGINEERING = "engineering"
    OPERATIONS = "operations"
    COMPLIANCE = "compliance"
    VIEWER = "viewer"


class PaymentStatus(str, enum.Enum):
    SUBMITTED = "submitted"
    IN_FLIGHT = "in_flight"
    DELAYED = "delayed"
    COMPLETED = "completed"
    REJECTED = "rejected"
    INVESTIGATING = "investigating"


class JourneyStage(str, enum.Enum):
    VALIDATION = "validation"
    SENDING_BANK = "sending_bank"
    COMPLIANCE = "compliance"
    FX_CONVERSION = "fx_conversion"
    INTERMEDIARY = "intermediary"
    BENEFICIARY_BANK = "beneficiary_bank"
    RECONCILIATION = "reconciliation"


class HopStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    DELAYED = "delayed"
    FAILED = "failed"
    SKIPPED = "skipped"


class CaseStatus(str, enum.Enum):
    OPEN = "open"
    IN_REVIEW = "in_review"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class Priority(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.VIEWER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    transaction_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    uetr: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # ISO 20022-style end-to-end id
    sender_name: Mapped[str] = mapped_column(String(255))
    sender_account: Mapped[str] = mapped_column(String(64))
    sender_bank: Mapped[str] = mapped_column(String(255))
    sender_country: Mapped[str] = mapped_column(String(2), default="US")
    beneficiary_name: Mapped[str] = mapped_column(String(255))
    beneficiary_account: Mapped[str] = mapped_column(String(64))
    beneficiary_bank: Mapped[str] = mapped_column(String(255))
    beneficiary_country: Mapped[str] = mapped_column(String(2), default="GB")
    source_currency: Mapped[str] = mapped_column(String(3), default="USD")
    target_currency: Mapped[str] = mapped_column(String(3), default="GBP")
    original_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    expected_beneficiary_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    received_beneficiary_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    status: Mapped[PaymentStatus] = mapped_column(Enum(PaymentStatus), default=PaymentStatus.SUBMITTED)
    current_stage: Mapped[JourneyStage] = mapped_column(
        Enum(JourneyStage), default=JourneyStage.VALIDATION
    )
    current_location: Mapped[str] = mapped_column(String(255), default="Originator gateway")
    iso20022_message_type: Mapped[str] = mapped_column(String(32), default="pacs.008")
    purpose: Mapped[str | None] = mapped_column(String(255), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    hops: Mapped[list[JourneyHop]] = relationship(back_populates="payment", order_by="JourneyHop.sequence")
    cases: Mapped[list[InvestigationCase]] = relationship(back_populates="payment")


class JourneyHop(Base):
    __tablename__ = "journey_hops"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    payment_id: Mapped[str] = mapped_column(ForeignKey("payments.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    stage: Mapped[JourneyStage] = mapped_column(Enum(JourneyStage))
    institution: Mapped[str] = mapped_column(String(255))
    status: Mapped[HopStatus] = mapped_column(Enum(HopStatus), default=HopStatus.PENDING)
    iso_message_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    iso_status_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    fee_currency: Mapped[str] = mapped_column(String(3), default="USD")
    fx_rate: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    fx_expected_rate: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    amount_in: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    amount_out: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    currency_in: Mapped[str | None] = mapped_column(String(3), nullable=True)
    currency_out: Mapped[str | None] = mapped_column(String(3), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delay_hours: Mapped[float] = mapped_column(default=0.0)
    delay_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    technical_params: Mapped[dict] = mapped_column(JSON, default=dict)
    service_logs: Mapped[list] = mapped_column(JSON, default=list)

    payment: Mapped[Payment] = relationship(back_populates="hops")


class InvestigationCase(Base):
    __tablename__ = "investigation_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    payment_id: Mapped[str] = mapped_column(ForeignKey("payments.id"), index=True)
    status: Mapped[CaseStatus] = mapped_column(Enum(CaseStatus), default=CaseStatus.OPEN)
    priority: Mapped[Priority] = mapped_column(Enum(Priority), default=Priority.MEDIUM)
    issue_type: Mapped[str] = mapped_column(String(64))  # delay | value_leakage | rejection | duplicate
    title: Mapped[str] = mapped_column(String(255))
    summary: Mapped[str] = mapped_column(Text)

    # Attribution outputs
    total_fees: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    fx_difference: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    value_difference: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    main_delay_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    delay_location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    delay_duration_hours: Mapped[float] = mapped_column(default=0.0)
    fee_breakdown: Mapped[list] = mapped_column(JSON, default=list)
    leakage_report: Mapped[dict] = mapped_column(JSON, default=dict)

    technical_report: Mapped[dict] = mapped_column(JSON, default=dict)
    business_report: Mapped[dict] = mapped_column(JSON, default=dict)
    recommended_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    responsible_team: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resolution_deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    payment: Mapped[Payment] = relationship(back_populates="cases")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(128))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class DeadLetterEvent(Base):
    __tablename__ = "dead_letter_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    topic: Mapped[str] = mapped_column(String(128))
    payload: Mapped[dict] = mapped_column(JSON)
    error: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
