"""Payment Value Leakage and Delay Attribution Engine."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from app.models import JourneyHop, Payment, Priority


@dataclass
class AttributionResult:
    original_amount: Decimal
    total_fees: Decimal
    fx_difference: Decimal
    received_amount: Decimal
    value_difference: Decimal
    fee_breakdown: list[dict[str, Any]]
    main_delay_reason: str | None
    delay_location: str | None
    delay_duration_hours: float
    priority: Priority
    leakage_report: dict[str, Any]
    narrative: str


class ValueLeakageAttributionEngine:
    """Explain where a payment lost monetary value and time across the journey."""

    def analyze(self, payment: Payment, hops: list[JourneyHop]) -> AttributionResult:
        fee_breakdown: list[dict[str, Any]] = []
        total_fees = Decimal("0.00")
        fx_difference = Decimal("0.00")

        for hop in hops:
            if hop.fee_amount and hop.fee_amount > 0:
                fee_breakdown.append(
                    {
                        "stage": hop.stage.value,
                        "institution": hop.institution,
                        "fee_amount": float(hop.fee_amount),
                        "fee_currency": hop.fee_currency,
                        "label": f"{hop.institution} fee",
                    }
                )
                # Normalize fees to source currency for summary (demo assumption: USD fees)
                total_fees += Decimal(str(hop.fee_amount))

            if (
                hop.stage.value == "fx_conversion"
                and hop.fx_rate is not None
                and hop.fx_expected_rate is not None
                and hop.amount_in is not None
            ):
                expected_out = (Decimal(str(hop.amount_in)) * Decimal(str(hop.fx_expected_rate))).quantize(
                    Decimal("0.01")
                )
                actual_out = Decimal(str(hop.amount_out or 0))
                # Convert FX shortfall back to approx source currency using expected rate
                if hop.fx_expected_rate > 0:
                    shortfall_target = expected_out - actual_out
                    fx_difference += (shortfall_target / Decimal(str(hop.fx_expected_rate))).quantize(
                        Decimal("0.01")
                    )

        received = payment.received_beneficiary_amount
        if received is None:
            # Estimate received in source-currency equivalent for incomplete journeys
            received_equiv = payment.original_amount - total_fees - fx_difference
        else:
            # Compare expected vs received in target currency, map difference to source approx
            expected = payment.expected_beneficiary_amount
            target_shortfall = expected - received
            # Use last FX expected rate if available else 1:1 display in source terms via ratio
            fx_hop = next((h for h in hops if h.fx_expected_rate), None)
            if fx_hop and fx_hop.fx_expected_rate and fx_hop.fx_expected_rate > 0:
                received_equiv = payment.original_amount - total_fees - (
                    target_shortfall / Decimal(str(fx_hop.fx_expected_rate))
                ).quantize(Decimal("0.01"))
                # Prefer explicit fx_difference from hop math when available
                if fx_difference == 0 and target_shortfall > 0:
                    fx_difference = (target_shortfall / Decimal(str(fx_hop.fx_expected_rate))).quantize(
                        Decimal("0.01")
                    )
            else:
                received_equiv = received

        value_difference = (payment.original_amount - (
            payment.received_beneficiary_amount
            if payment.received_beneficiary_amount is not None
            and payment.source_currency == payment.target_currency
            else (payment.original_amount - total_fees - fx_difference)
        )).quantize(Decimal("0.01"))

        # Prefer explicit sum of fees + fx as value difference in source currency
        value_difference = (total_fees + fx_difference).quantize(Decimal("0.01"))
        received_source_equiv = (payment.original_amount - value_difference).quantize(Decimal("0.01"))

        delayed = [h for h in hops if h.delay_hours and h.delay_hours > 0]
        delayed.sort(key=lambda h: h.delay_hours, reverse=True)
        main = delayed[0] if delayed else None
        delay_hours = float(sum(h.delay_hours or 0 for h in hops))

        if delay_hours >= 12 or value_difference >= Decimal("2000"):
            priority = Priority.HIGH
        elif delay_hours >= 4 or value_difference >= Decimal("500"):
            priority = Priority.MEDIUM
        else:
            priority = Priority.LOW
        if delay_hours >= 24 or value_difference >= Decimal("5000"):
            priority = Priority.CRITICAL

        leakage_report = {
            "original_payment": float(payment.original_amount),
            "currency": payment.source_currency,
            "fee_lines": fee_breakdown,
            "total_fees": float(total_fees),
            "foreign_exchange_difference": float(fx_difference),
            "final_beneficiary_amount_target": float(payment.received_beneficiary_amount or 0),
            "final_beneficiary_currency": payment.target_currency,
            "source_currency_equivalent_after_leakage": float(received_source_equiv),
            "total_value_difference": float(value_difference),
            "main_delay": main.delay_reason if main else None,
            "delay_location": main.institution if main else None,
            "delay_duration_hours": round(delay_hours, 2),
            "business_priority": priority.value,
        }

        narrative = self._narrative(
            payment=payment,
            value_difference=value_difference,
            total_fees=total_fees,
            fx_difference=fx_difference,
            main=main,
            delay_hours=delay_hours,
        )

        return AttributionResult(
            original_amount=payment.original_amount,
            total_fees=total_fees,
            fx_difference=fx_difference,
            received_amount=payment.received_beneficiary_amount or received_source_equiv,
            value_difference=value_difference,
            fee_breakdown=fee_breakdown,
            main_delay_reason=main.delay_reason if main else None,
            delay_location=main.institution if main else None,
            delay_duration_hours=round(delay_hours, 2),
            priority=priority,
            leakage_report=leakage_report,
            narrative=narrative,
        )

    @staticmethod
    def _narrative(
        *,
        payment: Payment,
        value_difference: Decimal,
        total_fees: Decimal,
        fx_difference: Decimal,
        main: JourneyHop | None,
        delay_hours: float,
    ) -> str:
        parts = [
            f"The beneficiary impact for transaction {payment.transaction_id} is approximately "
            f"{payment.source_currency} {value_difference} below the original "
            f"{payment.source_currency} {payment.original_amount}."
        ]
        causes = []
        if total_fees > 0:
            causes.append(f"bank/intermediary fees of {payment.source_currency} {total_fees}")
        if fx_difference > 0:
            causes.append(f"an FX rate difference of about {payment.source_currency} {fx_difference}")
        if causes:
            parts.append("This value difference is explained by " + " and ".join(causes) + ".")
        if main and delay_hours > 0:
            parts.append(
                f"The payment was also delayed for {delay_hours:.0f} hours at {main.institution} "
                f"({main.delay_reason or main.stage.value})."
            )
        parts.append(
            "Payments Operations should verify fee agreements and FX rate application, "
            "then confirm compliance clearance if screening is still open."
        )
        return " ".join(parts)
