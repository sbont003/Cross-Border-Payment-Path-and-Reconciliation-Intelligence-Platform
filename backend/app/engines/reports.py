"""Generate technical and business investigation reports."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.engines.attribution import AttributionResult
from app.models import JourneyHop, Payment


class ReportEngine:
    def technical_report(
        self,
        payment: Payment,
        hops: list[JourneyHop],
        attribution: AttributionResult,
    ) -> dict[str, Any]:
        failed = [h for h in hops if h.status.value in {"failed", "delayed"}]
        return {
            "audience": "engineering",
            "transaction_id": payment.transaction_id,
            "uetr": payment.uetr,
            "iso20022_message_type": payment.iso20022_message_type,
            "current_stage": payment.current_stage.value,
            "current_location": payment.current_location,
            "payment_status": payment.status.value,
            "hops": [
                {
                    "sequence": h.sequence,
                    "stage": h.stage.value,
                    "institution": h.institution,
                    "status": h.status.value,
                    "iso_message_type": h.iso_message_type,
                    "iso_status_code": h.iso_status_code,
                    "error_code": h.error_code,
                    "fee_amount": float(h.fee_amount or 0),
                    "fx_rate": float(h.fx_rate) if h.fx_rate is not None else None,
                    "fx_expected_rate": float(h.fx_expected_rate) if h.fx_expected_rate is not None else None,
                    "amount_in": float(h.amount_in) if h.amount_in is not None else None,
                    "amount_out": float(h.amount_out) if h.amount_out is not None else None,
                    "delay_hours": h.delay_hours,
                    "timestamps": {
                        "started_at": h.started_at.isoformat() if h.started_at else None,
                        "completed_at": h.completed_at.isoformat() if h.completed_at else None,
                    },
                    "technical_params": h.technical_params,
                    "service_logs": h.service_logs,
                }
                for h in hops
            ],
            "expected_vs_received": {
                "original_amount": float(payment.original_amount),
                "expected_beneficiary_amount": float(payment.expected_beneficiary_amount),
                "received_beneficiary_amount": float(payment.received_beneficiary_amount or 0),
                "source_currency": payment.source_currency,
                "target_currency": payment.target_currency,
            },
            "compliance_screening": self._compliance_status(hops),
            "fx_calculation": attribution.leakage_report.get("foreign_exchange_difference"),
            "issue_hops": [
                {
                    "institution": h.institution,
                    "stage": h.stage.value,
                    "status": h.status.value,
                    "error_code": h.error_code,
                    "message": h.message,
                }
                for h in failed
            ],
            "analysis_engine": "ReportEngine/v1",
        }

    def business_report(
        self,
        payment: Payment,
        attribution: AttributionResult,
    ) -> dict[str, Any]:
        deadline = datetime.utcnow() + timedelta(hours=8 if attribution.priority.value in {"high", "critical"} else 24)
        team = "Payments Operations"
        if attribution.main_delay_reason and "compliance" in attribution.main_delay_reason.lower():
            team = "Compliance Operations"
        return {
            "audience": "operations",
            "summary": attribution.narrative,
            "payment_amount_affected": float(payment.original_amount),
            "customer": payment.sender_name,
            "beneficiary": payment.beneficiary_name,
            "current_payment_location": payment.current_location,
            "reason_for_delay": attribution.main_delay_reason,
            "delay_location": attribution.delay_location,
            "delay_duration_hours": attribution.delay_duration_hours,
            "amount_expected": float(payment.expected_beneficiary_amount),
            "amount_received": float(payment.received_beneficiary_amount or 0),
            "total_fees_deducted": float(attribution.total_fees),
            "financial_value_difference": float(attribution.value_difference),
            "estimated_resolution_deadline": deadline.isoformat(),
            "responsible_operations_team": team,
            "recommended_investigation_action": (
                "Verify intermediary fee schedule and contracted FX margin; "
                "confirm compliance screening release; update customer with ETA."
            ),
            "priority": attribution.priority.value,
            "leakage": attribution.leakage_report,
        }

    @staticmethod
    def _compliance_status(hops: list[JourneyHop]) -> dict[str, Any]:
        comp = next((h for h in hops if h.stage.value == "compliance"), None)
        if not comp:
            return {"status": "not_applicable"}
        return {
            "status": comp.status.value,
            "institution": comp.institution,
            "iso_status_code": comp.iso_status_code,
            "delay_hours": comp.delay_hours,
            "message": comp.message,
        }
