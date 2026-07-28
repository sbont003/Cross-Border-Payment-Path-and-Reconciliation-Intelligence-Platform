from celery import Celery
from app.config import get_settings

settings = get_settings()
celery_app = Celery(
    "payment_path_intel",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json")


@celery_app.task(name="cases.reattribute")
def reattribute(case_id: str) -> dict:
    from app.database import SessionLocal
    from app.engines.attribution import ValueLeakageAttributionEngine
    from app.engines.reports import ReportEngine
    from app.models import InvestigationCase

    db = SessionLocal()
    try:
        case = db.get(InvestigationCase, case_id)
        if not case:
            return {"ok": False}
        hops = sorted(case.payment.hops, key=lambda h: h.sequence)
        attribution = ValueLeakageAttributionEngine().analyze(case.payment, hops)
        case.total_fees = attribution.total_fees
        case.fx_difference = attribution.fx_difference
        case.value_difference = attribution.value_difference
        case.leakage_report = attribution.leakage_report
        case.technical_report = ReportEngine().technical_report(case.payment, hops, attribution)
        case.business_report = ReportEngine().business_report(case.payment, attribution)
        case.summary = attribution.narrative
        db.commit()
        return {"ok": True, "case_id": case_id, "value_difference": float(case.value_difference)}
    finally:
        db.close()
