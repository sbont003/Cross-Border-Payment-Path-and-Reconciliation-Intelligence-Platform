"""API and attribution engine tests."""
from __future__ import annotations

import os
from decimal import Decimal

os.environ["USE_SQLITE"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.security import hash_password
from app.database import Base, get_db
from app.engines.attribution import ValueLeakageAttributionEngine
from app.main import app
from app.models import (
    HopStatus,
    JourneyHop,
    JourneyStage,
    Payment,
    PaymentStatus,
    User,
    UserRole,
)

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    for email, name, password, role in [
        ("admin@test.local", "Admin", "admin123", UserRole.ADMIN),
        ("ops@test.local", "Ops", "ops123", UserRole.OPERATIONS),
    ]:
        session.add(
            User(email=email, full_name=name, hashed_password=hash_password(password), role=role)
        )
    session.commit()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db):
    def _override():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_attribution_matches_brief_example():
    payment = Payment(
        transaction_id="T1",
        uetr="u1",
        sender_name="A",
        sender_account="1",
        sender_bank="SB",
        beneficiary_name="B",
        beneficiary_account="2",
        beneficiary_bank="BB",
        original_amount=Decimal("100000"),
        expected_beneficiary_amount=Decimal("79000"),
        received_beneficiary_amount=Decimal("77220"),
        source_currency="USD",
        target_currency="GBP",
        status=PaymentStatus.COMPLETED,
        current_stage=JourneyStage.RECONCILIATION,
        current_location="BB",
    )
    hops = [
        JourneyHop(
            payment_id="x",
            sequence=2,
            stage=JourneyStage.SENDING_BANK,
            institution="Sending Bank",
            status=HopStatus.COMPLETED,
            fee_amount=Decimal("250"),
        ),
        JourneyHop(
            payment_id="x",
            sequence=3,
            stage=JourneyStage.COMPLIANCE,
            institution="Intermediary Bank 2",
            status=HopStatus.COMPLETED,
            delay_hours=19,
            delay_reason="Compliance review",
        ),
        JourneyHop(
            payment_id="x",
            sequence=4,
            stage=JourneyStage.FX_CONVERSION,
            institution="FX",
            status=HopStatus.COMPLETED,
            amount_in=Decimal("99750"),
            amount_out=Decimal("77620"),
            fx_expected_rate=Decimal("0.79"),
            fx_rate=Decimal("0.778"),
        ),
        JourneyHop(
            payment_id="x",
            sequence=5,
            stage=JourneyStage.INTERMEDIARY,
            institution="Intermediary Bank 2",
            status=HopStatus.COMPLETED,
            fee_amount=Decimal("400"),
        ),
    ]
    result = ValueLeakageAttributionEngine().analyze(payment, hops)
    assert result.total_fees == Decimal("650.00")
    assert result.fx_difference >= Decimal("1400")
    assert result.value_difference == result.total_fees + result.fx_difference
    assert result.delay_duration_hours == 19
    assert "Intermediary Bank 2" in (result.delay_location or "")
    assert "Compliance review" in (result.main_delay_reason or "")


def test_create_payment_and_investigate(client):
    token = _login(client, "admin@test.local", "admin123")
    headers = {"Authorization": f"Bearer {token}"}
    create = client.post(
        "/api/v1/payments",
        headers=headers,
        json={
            "sender_name": "Acme",
            "sender_account": "1",
            "sender_bank": "Bank A",
            "beneficiary_name": "Beta",
            "beneficiary_account": "2",
            "beneficiary_bank": "Bank B",
            "original_amount": "10000",
            "expected_beneficiary_amount": "9000",
            "source_currency": "USD",
            "target_currency": "EUR",
        },
    )
    assert create.status_code == 201, create.text
    payment_id = create.json()["id"]
    detail = client.get(f"/api/v1/payments/{payment_id}", headers=headers)
    assert detail.status_code == 200
    assert len(detail.json()["hops"]) == 7

    client.post(
        f"/api/v1/payments/{payment_id}/hops/advance",
        headers=headers,
        json={
            "sequence": 2,
            "status": "completed",
            "fee_amount": "100",
            "amount_out": "9900",
        },
    )
    client.post(
        f"/api/v1/payments/{payment_id}/hops/advance",
        headers=headers,
        json={
            "sequence": 3,
            "status": "delayed",
            "delay_hours": 5,
            "delay_reason": "Compliance review",
        },
    )
    inv = client.post(f"/api/v1/payments/{payment_id}/investigate", headers=headers)
    assert inv.status_code == 201, inv.text
    body = inv.json()
    assert body["total_fees"] == "100.00" or float(body["total_fees"]) == 100
    assert body["delay_duration_hours"] >= 5
    assert "business_report" in body
    assert "technical_report" in body
    assert "leakage_report" in body


def test_dashboard(client):
    token = _login(client, "ops@test.local", "ops123")
    resp = client.get("/api/v1/dashboard/stats", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert "open_cases" in resp.json()
