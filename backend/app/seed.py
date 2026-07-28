"""Seed demo users and the classic $100k leakage scenario."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.models import HopStatus, User, UserRole
from app.services import payment_service

DEMO_USERS = [
    ("admin@pay.local", "Admin User", "admin123", UserRole.ADMIN),
    ("eng@pay.local", "Engineering Analyst", "eng123", UserRole.ENGINEERING),
    ("ops@pay.local", "Payments Operations", "ops123", UserRole.OPERATIONS),
    ("compliance@pay.local", "Compliance Analyst", "comp123", UserRole.COMPLIANCE),
    ("viewer@pay.local", "Read Only", "viewer123", UserRole.VIEWER),
]


def seed(db: Session) -> None:
    if db.query(User).count() == 0:
        for email, name, password, role in DEMO_USERS:
            db.add(
                User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password(password),
                    role=role,
                )
            )
        db.commit()

    from app.models import Payment

    if db.query(Payment).count() > 0:
        return

    # Scenario from the project brief: $100,000 -> $97,850 equiv with fees + FX + compliance delay
    payment = payment_service.create_payment(
        db,
        {
            "transaction_id": "XP-100000-DEMO",
            "sender_name": "Northstar Manufacturing LLC",
            "sender_account": "US1122334455",
            "sender_bank": "First National Bank USA",
            "sender_country": "US",
            "beneficiary_name": "Thames Components Ltd",
            "beneficiary_account": "GB98MIDL07009312345678",
            "beneficiary_bank": "Midlands Clearing Bank",
            "beneficiary_country": "GB",
            "source_currency": "USD",
            "target_currency": "GBP",
            "original_amount": Decimal("100000.00"),
            # Expected GBP assuming contracted rate 0.79 on full amount before opaque deductions
            "expected_beneficiary_amount": Decimal("79000.00"),
            "purpose": "Supplier invoice INV-88421",
            "institutions": {
                "compliance": "Global AML Screening Hub",
                "fx_conversion": "Corridor FX Desk",
                "intermediary": "Intermediary Bank 2 (EU Correspondent)",
            },
        },
    )

    # 1 validation ok
    payment_service.advance_hop(
        db,
        payment,
        sequence=1,
        status=HopStatus.COMPLETED,
        amount_in=Decimal("100000"),
        amount_out=Decimal("100000"),
        iso_status_code="ACTC",
        message="pacs.008 accepted",
        service_logs=["gateway: schema validation passed"],
    )

    # 2 sending bank fee $250
    payment_service.advance_hop(
        db,
        payment,
        sequence=2,
        status=HopStatus.COMPLETED,
        fee_amount=Decimal("250.00"),
        amount_in=Decimal("100000"),
        amount_out=Decimal("99750"),
        iso_status_code="ACSP",
        message="Sending bank processed with uplift fee",
        service_logs=["sending-bank: fee schedule STD-XB applied"],
    )

    # 3 compliance delay 19h
    payment_service.advance_hop(
        db,
        payment,
        sequence=3,
        status=HopStatus.DELAYED,
        amount_in=Decimal("99750"),
        amount_out=Decimal("99750"),
        delay_hours=19,
        delay_reason="Compliance review",
        iso_status_code="PDNG",
        message="Enhanced due diligence hold",
        technical_params={"screening_list": "sanctions+pep", "case_ref": "AML-44291"},
        service_logs=["aml-hub: manual review queued", "aml-hub: released after 19h"],
    )
    # mark completed after delay for journey continuity
    payment_service.advance_hop(
        db,
        payment,
        sequence=3,
        status=HopStatus.COMPLETED,
        amount_in=Decimal("99750"),
        amount_out=Decimal("99750"),
        delay_hours=19,
        delay_reason="Compliance review",
        iso_status_code="ACCC",
        message="Compliance cleared",
    )

    # 4 FX: expected 0.79, applied worse effective outcome (~$1500 source leakage)
    # 99750 * 0.79 = 78802.50 expected; apply rate that yields ~$1500 USD equivalent shortfall
    payment_service.advance_hop(
        db,
        payment,
        sequence=4,
        status=HopStatus.COMPLETED,
        amount_in=Decimal("99750"),
        amount_out=Decimal("77620.00"),  # shortfall vs 78802.50 ~= 1182.5 GBP ~ $1500 at 0.79
        currency_out="GBP",
        fx_expected_rate=Decimal("0.79000000"),
        fx_rate=Decimal("0.77804511"),
        iso_status_code="ACSP",
        message="FX converted with corridor margin",
        technical_params={"pair": "USD/GBP", "margin_bps": 150},
        service_logs=["fx-desk: applied board rate + margin"],
    )

    # 5 intermediary fee $400
    payment_service.advance_hop(
        db,
        payment,
        sequence=5,
        status=HopStatus.COMPLETED,
        fee_amount=Decimal("400.00"),
        amount_in=Decimal("77620.00"),
        amount_out=Decimal("77220.00"),  # fee taken in GBP approx; demo keeps USD fee attribution
        currency_out="GBP",
        iso_status_code="ACSP",
        message="Correspondent deducted handling fee",
        service_logs=["intermediary-2: OUR/SHA fee applied"],
    )

    # 6 beneficiary bank completes — received GBP equivalent of $97,850 story
    # Brief: beneficiary receives equivalent of only $97,850
    # We'll set received GBP and let attribution use fee+fx USD totals (250+400+1500=2150)
    payment_service.advance_hop(
        db,
        payment,
        sequence=6,
        status=HopStatus.COMPLETED,
        amount_in=Decimal("77220.00"),
        amount_out=Decimal("77220.00"),
        currency_out="GBP",
        received_beneficiary_amount=Decimal("77220.00"),
        iso_status_code="ACCC",
        message="Credited to beneficiary account",
        service_logs=["beneficiary-bank: credit posted"],
    )

    # 7 reconciliation detects value difference
    payment_service.advance_hop(
        db,
        payment,
        sequence=7,
        status=HopStatus.COMPLETED,
        amount_in=Decimal("77220.00"),
        amount_out=Decimal("77220.00"),
        currency_out="GBP",
        received_beneficiary_amount=Decimal("77220.00"),
        iso_status_code="ACCC",
        message="Reconciliation break: value leakage detected",
        service_logs=["recon: expected 79000 GBP vs received 77220 GBP"],
    )

    payment_service.open_investigation(db, payment)

    # Second simpler delayed payment
    p2 = payment_service.create_payment(
        db,
        {
            "transaction_id": "XP-55000-DEMO",
            "sender_name": "Helios Energy Inc",
            "sender_account": "US9988776655",
            "sender_bank": "Pacific Wire Bank",
            "beneficiary_name": "Berlin Solar GmbH",
            "beneficiary_account": "DE89370400440532013000",
            "beneficiary_bank": "Deutsche Handelsbank",
            "beneficiary_country": "DE",
            "source_currency": "USD",
            "target_currency": "EUR",
            "original_amount": Decimal("55000.00"),
            "expected_beneficiary_amount": Decimal("50500.00"),
            "purpose": "Equipment deposit",
        },
    )
    payment_service.advance_hop(db, p2, sequence=1, status=HopStatus.COMPLETED, amount_out=Decimal("55000"))
    payment_service.advance_hop(
        db,
        p2,
        sequence=2,
        status=HopStatus.COMPLETED,
        fee_amount=Decimal("100"),
        amount_out=Decimal("54900"),
    )
    payment_service.advance_hop(
        db,
        p2,
        sequence=3,
        status=HopStatus.DELAYED,
        delay_hours=6,
        delay_reason="Fraud score review",
        iso_status_code="PDNG",
        message="Fraud engine pending",
    )
