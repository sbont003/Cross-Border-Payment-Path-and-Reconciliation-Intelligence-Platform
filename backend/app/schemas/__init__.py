"""Pydantic schemas."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models import CaseStatus, HopStatus, JourneyStage, PaymentStatus, Priority, UserRole


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool


class PaymentCreate(BaseModel):
    transaction_id: str | None = None
    sender_name: str
    sender_account: str
    sender_bank: str
    sender_country: str = "US"
    beneficiary_name: str
    beneficiary_account: str
    beneficiary_bank: str
    beneficiary_country: str = "GB"
    source_currency: str = "USD"
    target_currency: str = "GBP"
    original_amount: Decimal
    expected_beneficiary_amount: Decimal | None = None
    purpose: str | None = None
    institutions: dict[str, str] = Field(default_factory=dict)


class JourneyHopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    sequence: int
    stage: JourneyStage
    institution: str
    status: HopStatus
    iso_message_type: str | None
    iso_status_code: str | None
    fee_amount: Decimal
    fee_currency: str
    fx_rate: Decimal | None
    fx_expected_rate: Decimal | None
    amount_in: Decimal | None
    amount_out: Decimal | None
    currency_in: str | None
    currency_out: str | None
    delay_hours: float
    delay_reason: str | None
    error_code: str | None
    message: str | None
    started_at: datetime | None
    completed_at: datetime | None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    transaction_id: str
    uetr: str
    sender_name: str
    sender_bank: str
    sender_country: str
    beneficiary_name: str
    beneficiary_bank: str
    beneficiary_country: str
    source_currency: str
    target_currency: str
    original_amount: Decimal
    expected_beneficiary_amount: Decimal
    received_beneficiary_amount: Decimal | None
    status: PaymentStatus
    current_stage: JourneyStage
    current_location: str
    iso20022_message_type: str
    purpose: str | None
    submitted_at: datetime
    completed_at: datetime | None


class PaymentDetail(PaymentOut):
    hops: list[JourneyHopOut] = []


class HopAdvanceRequest(BaseModel):
    sequence: int
    status: HopStatus
    fee_amount: Decimal = Decimal("0")
    fee_currency: str = "USD"
    fx_rate: Decimal | None = None
    fx_expected_rate: Decimal | None = None
    amount_in: Decimal | None = None
    amount_out: Decimal | None = None
    currency_out: str | None = None
    delay_hours: float = 0
    delay_reason: str | None = None
    error_code: str | None = None
    message: str | None = None
    iso_status_code: str | None = None
    technical_params: dict[str, Any] = Field(default_factory=dict)
    service_logs: list[str] = Field(default_factory=list)
    received_beneficiary_amount: Decimal | None = None


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    payment_id: str
    status: CaseStatus
    priority: Priority
    issue_type: str
    title: str
    summary: str
    total_fees: Decimal
    fx_difference: Decimal
    value_difference: Decimal
    main_delay_reason: str | None
    delay_location: str | None
    delay_duration_hours: float
    fee_breakdown: list
    leakage_report: dict[str, Any]
    technical_report: dict[str, Any]
    business_report: dict[str, Any]
    recommended_action: str | None
    responsible_team: str | None
    resolution_deadline: datetime | None
    created_at: datetime


class CaseDetail(CaseOut):
    payment: PaymentOut | None = None


class DashboardStats(BaseModel):
    total_payments: int
    in_flight: int
    delayed: int
    open_cases: int
    total_value_leakage: Decimal
    avg_delay_hours: float
    cases_by_priority: dict[str, int]
    leakage_trend_7d: list[dict[str, Any]]
