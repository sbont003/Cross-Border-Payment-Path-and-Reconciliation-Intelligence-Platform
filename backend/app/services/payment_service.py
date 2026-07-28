"""Payment journey orchestration and investigation services."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.engines.attribution import ValueLeakageAttributionEngine
from app.engines.reports import ReportEngine
from app.kafka.bus import event_bus
from app.models import (
    AuditLog,
    CaseStatus,
    HopStatus,
    InvestigationCase,
    JourneyHop,
    JourneyStage,
    Payment,
    PaymentStatus,
    User,
)

attribution_engine = ValueLeakageAttributionEngine()
report_engine = ReportEngine()

DEFAULT_PATH = [
    (JourneyStage.VALIDATION, "Payment Gateway"),
    (JourneyStage.SENDING_BANK, "Sending Bank"),
    (JourneyStage.COMPLIANCE, "Compliance Screening Service"),
    (JourneyStage.FX_CONVERSION, "FX Conversion Service"),
    (JourneyStage.INTERMEDIARY, "Intermediary Bank"),
    (JourneyStage.BENEFICIARY_BANK, "Beneficiary Bank"),
    (JourneyStage.RECONCILIATION, "Reconciliation Engine"),
]


def write_audit(
    db: Session,
    *,
    user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
        )
    )


def create_payment(db: Session, data: dict[str, Any], user: User | None = None) -> Payment:
    original = Decimal(str(data["original_amount"]))
    expected = Decimal(str(data.get("expected_beneficiary_amount") or original))
    txn = data.get("transaction_id") or f"XP-{uuid.uuid4().hex[:10].upper()}"
    uetr = data.get("uetr") or str(uuid.uuid4())

    payment = Payment(
        transaction_id=txn,
        uetr=uetr,
        sender_name=data["sender_name"],
        sender_account=data["sender_account"],
        sender_bank=data["sender_bank"],
        sender_country=data.get("sender_country", "US"),
        beneficiary_name=data["beneficiary_name"],
        beneficiary_account=data["beneficiary_account"],
        beneficiary_bank=data["beneficiary_bank"],
        beneficiary_country=data.get("beneficiary_country", "GB"),
        source_currency=data.get("source_currency", "USD"),
        target_currency=data.get("target_currency", "GBP"),
        original_amount=original,
        expected_beneficiary_amount=expected,
        status=PaymentStatus.SUBMITTED,
        current_stage=JourneyStage.VALIDATION,
        current_location="Originator gateway",
        purpose=data.get("purpose"),
        iso20022_message_type=data.get("iso20022_message_type", "pacs.008"),
    )
    db.add(payment)
    db.flush()

    for idx, (stage, default_name) in enumerate(DEFAULT_PATH, start=1):
        institution = data.get("institutions", {}).get(stage.value, default_name)
        if stage == JourneyStage.SENDING_BANK:
            institution = payment.sender_bank
        if stage == JourneyStage.BENEFICIARY_BANK:
            institution = payment.beneficiary_bank
        db.add(
            JourneyHop(
                payment_id=payment.id,
                sequence=idx,
                stage=stage,
                institution=institution,
                status=HopStatus.PENDING,
                iso_message_type="pacs.008" if idx == 1 else "pacs.002",
                currency_in=payment.source_currency,
                currency_out=payment.source_currency,
            )
        )

    event_bus.publish(
        {
            "type": "payment.submitted",
            "transaction_id": payment.transaction_id,
            "uetr": payment.uetr,
            "amount": float(original),
            "message_type": payment.iso20022_message_type,
        }
    )
    write_audit(
        db,
        user_id=user.id if user else None,
        action="payment.created",
        entity_type="payment",
        entity_id=payment.id,
        details={"transaction_id": payment.transaction_id},
    )
    db.commit()
    db.refresh(payment)
    return payment


def advance_hop(
    db: Session,
    payment: Payment,
    *,
    sequence: int,
    status: HopStatus,
    fee_amount: Decimal = Decimal("0"),
    fee_currency: str = "USD",
    fx_rate: Decimal | None = None,
    fx_expected_rate: Decimal | None = None,
    amount_in: Decimal | None = None,
    amount_out: Decimal | None = None,
    currency_out: str | None = None,
    delay_hours: float = 0,
    delay_reason: str | None = None,
    error_code: str | None = None,
    message: str | None = None,
    iso_status_code: str | None = None,
    technical_params: dict[str, Any] | None = None,
    service_logs: list[str] | None = None,
    received_beneficiary_amount: Decimal | None = None,
    user: User | None = None,
) -> Payment:
    hop = next((h for h in payment.hops if h.sequence == sequence), None)
    if not hop:
        raise ValueError(f"Hop sequence {sequence} not found")

    now = datetime.utcnow()
    hop.status = status
    hop.started_at = hop.started_at or now - timedelta(hours=delay_hours or 0.1)
    hop.completed_at = now if status in {HopStatus.COMPLETED, HopStatus.FAILED} else None
    hop.fee_amount = fee_amount
    hop.fee_currency = fee_currency
    hop.fx_rate = fx_rate
    hop.fx_expected_rate = fx_expected_rate
    hop.amount_in = amount_in if amount_in is not None else payment.original_amount
    hop.amount_out = amount_out
    if currency_out:
        hop.currency_out = currency_out
    hop.delay_hours = delay_hours
    hop.delay_reason = delay_reason
    hop.error_code = error_code
    hop.message = message
    hop.iso_status_code = iso_status_code
    hop.technical_params = technical_params or {}
    hop.service_logs = service_logs or []

    payment.current_stage = hop.stage
    payment.current_location = hop.institution
    payment.updated_at = now

    if status == HopStatus.FAILED:
        payment.status = PaymentStatus.REJECTED
    elif status == HopStatus.DELAYED or delay_hours >= 4:
        payment.status = PaymentStatus.DELAYED
    elif hop.stage == JourneyStage.RECONCILIATION and status == HopStatus.COMPLETED:
        payment.status = PaymentStatus.COMPLETED
        payment.completed_at = now
        if received_beneficiary_amount is not None:
            payment.received_beneficiary_amount = received_beneficiary_amount
    else:
        payment.status = PaymentStatus.IN_FLIGHT

    if received_beneficiary_amount is not None:
        payment.received_beneficiary_amount = received_beneficiary_amount

    event_bus.publish(
        {
            "type": "payment.hop_updated",
            "transaction_id": payment.transaction_id,
            "uetr": payment.uetr,
            "stage": hop.stage.value,
            "status": status.value,
            "institution": hop.institution,
            "iso_status_code": iso_status_code,
        }
    )
    write_audit(
        db,
        user_id=user.id if user else None,
        action="payment.hop_advanced",
        entity_type="payment",
        entity_id=payment.id,
        details={"sequence": sequence, "status": status.value, "stage": hop.stage.value},
    )
    db.commit()
    db.refresh(payment)
    return payment


def open_investigation(db: Session, payment: Payment, user: User | None = None) -> InvestigationCase:
    hops = sorted(payment.hops, key=lambda h: h.sequence)
    attribution = attribution_engine.analyze(payment, hops)
    technical = report_engine.technical_report(payment, hops, attribution)
    business = report_engine.business_report(payment, attribution)

    issue_type = "value_leakage"
    if attribution.delay_duration_hours >= 4 and attribution.value_difference > 0:
        issue_type = "delay_and_value_leakage"
    elif attribution.delay_duration_hours >= 4:
        issue_type = "delay"
    if payment.status == PaymentStatus.REJECTED:
        issue_type = "rejection"

    case = InvestigationCase(
        payment_id=payment.id,
        status=CaseStatus.OPEN,
        priority=attribution.priority,
        issue_type=issue_type,
        title=f"{issue_type.replace('_', ' ').title()} — {payment.transaction_id}",
        summary=attribution.narrative,
        total_fees=attribution.total_fees,
        fx_difference=attribution.fx_difference,
        value_difference=attribution.value_difference,
        main_delay_reason=attribution.main_delay_reason,
        delay_location=attribution.delay_location,
        delay_duration_hours=attribution.delay_duration_hours,
        fee_breakdown=attribution.fee_breakdown,
        leakage_report=attribution.leakage_report,
        technical_report=technical,
        business_report=business,
        recommended_action=business["recommended_investigation_action"],
        responsible_team=business["responsible_operations_team"],
        resolution_deadline=datetime.fromisoformat(business["estimated_resolution_deadline"]),
    )
    payment.status = PaymentStatus.INVESTIGATING
    db.add(case)
    write_audit(
        db,
        user_id=user.id if user else None,
        action="investigation.opened",
        entity_type="case",
        entity_id=None,
        details={"payment_id": payment.id, "priority": attribution.priority.value},
    )
    db.commit()
    db.refresh(case)
    return case
