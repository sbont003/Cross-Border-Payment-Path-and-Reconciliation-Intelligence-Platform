"""API routes."""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.auth.security import CurrentUser, create_access_token, require_roles, verify_password
from app.database import get_db
from app.models import (
    CaseStatus,
    InvestigationCase,
    Payment,
    PaymentStatus,
    User,
    UserRole,
)
from app.schemas import (
    CaseDetail,
    CaseOut,
    DashboardStats,
    HopAdvanceRequest,
    PaymentCreate,
    PaymentDetail,
    PaymentOut,
    Token,
    UserOut,
)
from app.services import payment_service

router = APIRouter()
auth_router = APIRouter(prefix="/auth", tags=["auth"])
payments_router = APIRouter(prefix="/payments", tags=["payments"])
cases_router = APIRouter(prefix="/cases", tags=["cases"])
dashboard_router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@auth_router.post("/login", response_model=Token)
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
) -> Token:
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return Token(access_token=create_access_token(user.id, user.role))


@auth_router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user


@payments_router.post("", response_model=PaymentOut, status_code=201)
def create_payment(
    payload: PaymentCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.OPERATIONS, UserRole.ENGINEERING))],
) -> Payment:
    if payload.transaction_id and db.query(Payment).filter(Payment.transaction_id == payload.transaction_id).first():
        raise HTTPException(status_code=409, detail="transaction_id already exists")
    return payment_service.create_payment(db, payload.model_dump(), user)


@payments_router.get("", response_model=list[PaymentOut])
def list_payments(
    db: Annotated[Session, Depends(get_db)],
    user: CurrentUser,
    status_filter: PaymentStatus | None = Query(None, alias="status"),
    limit: int = Query(50, le=200),
) -> list[Payment]:
    q = db.query(Payment).order_by(Payment.created_at.desc())
    if status_filter:
        q = q.filter(Payment.status == status_filter)
    return q.limit(limit).all()


@payments_router.get("/{payment_id}", response_model=PaymentDetail)
def get_payment(payment_id: str, db: Annotated[Session, Depends(get_db)], user: CurrentUser):
    payment = (
        db.query(Payment)
        .options(joinedload(Payment.hops))
        .filter(Payment.id == payment_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


@payments_router.post("/{payment_id}/hops/advance", response_model=PaymentDetail)
def advance_hop(
    payment_id: str,
    payload: HopAdvanceRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.ENGINEERING, UserRole.OPERATIONS))],
):
    payment = (
        db.query(Payment)
        .options(joinedload(Payment.hops))
        .filter(Payment.id == payment_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    try:
        payment_service.advance_hop(db, payment, user=user, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    payment = (
        db.query(Payment)
        .options(joinedload(Payment.hops))
        .filter(Payment.id == payment_id)
        .first()
    )
    return payment


@payments_router.post("/{payment_id}/investigate", response_model=CaseOut, status_code=201)
def investigate(
    payment_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.OPERATIONS, UserRole.ENGINEERING, UserRole.COMPLIANCE))],
) -> InvestigationCase:
    payment = (
        db.query(Payment)
        .options(joinedload(Payment.hops))
        .filter(Payment.id == payment_id)
        .first()
    )
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment_service.open_investigation(db, payment, user)


@cases_router.get("", response_model=list[CaseOut])
def list_cases(
    db: Annotated[Session, Depends(get_db)],
    user: CurrentUser,
    status_filter: CaseStatus | None = Query(None, alias="status"),
    limit: int = Query(50, le=200),
) -> list[InvestigationCase]:
    q = db.query(InvestigationCase).order_by(
        InvestigationCase.value_difference.desc(), InvestigationCase.created_at.desc()
    )
    if status_filter:
        q = q.filter(InvestigationCase.status == status_filter)
    return q.limit(limit).all()


@cases_router.get("/{case_id}", response_model=CaseDetail)
def get_case(case_id: str, db: Annotated[Session, Depends(get_db)], user: CurrentUser):
    case = (
        db.query(InvestigationCase)
        .options(joinedload(InvestigationCase.payment))
        .filter(InvestigationCase.id == case_id)
        .first()
    )
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    data = CaseOut.model_validate(case).model_dump()
    if user.role == UserRole.OPERATIONS:
        data["technical_report"] = {
            "note": "Technical details restricted for operations. See business_report and leakage_report."
        }
    return CaseDetail(**data, payment=PaymentOut.model_validate(case.payment) if case.payment else None)


@cases_router.get("/{case_id}/report/{report_type}")
def get_report(case_id: str, report_type: str, db: Annotated[Session, Depends(get_db)], user: CurrentUser):
    case = db.get(InvestigationCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    if report_type == "technical":
        if user.role == UserRole.OPERATIONS:
            raise HTTPException(status_code=403, detail="Operations cannot view technical reports")
        return case.technical_report
    if report_type == "business":
        return case.business_report
    if report_type == "leakage":
        return case.leakage_report
    raise HTTPException(status_code=400, detail="report_type must be technical, business, or leakage")


@dashboard_router.get("/stats", response_model=DashboardStats)
def stats(db: Annotated[Session, Depends(get_db)], user: CurrentUser) -> DashboardStats:
    total = db.query(func.count(Payment.id)).scalar() or 0
    in_flight = (
        db.query(func.count(Payment.id))
        .filter(Payment.status.in_([PaymentStatus.IN_FLIGHT, PaymentStatus.SUBMITTED]))
        .scalar()
        or 0
    )
    delayed = db.query(func.count(Payment.id)).filter(Payment.status == PaymentStatus.DELAYED).scalar() or 0
    open_cases = (
        db.query(func.count(InvestigationCase.id))
        .filter(InvestigationCase.status.in_([CaseStatus.OPEN, CaseStatus.IN_REVIEW, CaseStatus.ESCALATED]))
        .scalar()
        or 0
    )
    leakage = (
        db.query(func.coalesce(func.sum(InvestigationCase.value_difference), 0))
        .filter(InvestigationCase.status != CaseStatus.RESOLVED)
        .scalar()
    )
    avg_delay = db.query(func.coalesce(func.avg(InvestigationCase.delay_duration_hours), 0)).scalar() or 0

    by_priority: dict[str, int] = {}
    for level, count in (
        db.query(InvestigationCase.priority, func.count(InvestigationCase.id))
        .group_by(InvestigationCase.priority)
        .all()
    ):
        by_priority[level.value] = count

    trend = []
    for i in range(6, -1, -1):
        day = datetime.utcnow().date() - timedelta(days=i)
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)
        value = (
            db.query(func.coalesce(func.sum(InvestigationCase.value_difference), 0))
            .filter(InvestigationCase.created_at >= start, InvestigationCase.created_at < end)
            .scalar()
        )
        trend.append({"date": day.isoformat(), "value_leakage": float(value or 0)})

    return DashboardStats(
        total_payments=total,
        in_flight=in_flight,
        delayed=delayed,
        open_cases=open_cases,
        total_value_leakage=Decimal(str(leakage or 0)),
        avg_delay_hours=round(float(avg_delay), 2),
        cases_by_priority=by_priority,
        leakage_trend_7d=trend,
    )


router.include_router(auth_router)
router.include_router(payments_router)
router.include_router(cases_router)
router.include_router(dashboard_router)
