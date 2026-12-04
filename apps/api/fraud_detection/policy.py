"""Rule-based risk assessment.

This module owns the ``RiskPolicy`` port. ``TransferService`` depends on the
protocol, not on the implementation, so production could swap in an ML scorer
without touching the transfer flow (Open/Closed + Dependency Inversion).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Protocol

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

# Stable factor identifiers shared with the explanation layer.
RECIPIENT_BLOCKED = "recipient_blocked"
SINGLE_TRANSFER_LIMIT = "single_transfer_limit"
DAILY_LIMIT = "daily_limit"
WITHIN_LIMITS = "within_limits"


@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    score: int
    reason: str
    factors: tuple[str, ...] = ()


class RiskPolicy(Protocol):
    def assess(self, *, sender, receiver, amount: Decimal) -> RiskDecision: ...


def outflow_last_24h(sender) -> Decimal:
    """Sum of successful outflows for ``sender`` in the last 24 hours."""
    from transactions.models import Transaction

    since = timezone.now() - timedelta(hours=24)
    return (
        Transaction.objects.filter(
            wallet__user=sender,
            status=Transaction.SUCCESS,
            transaction_type__in=[Transaction.DEBIT, Transaction.TRANSFER],
            created_at__gte=since,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )


class RuleBasedRiskPolicy:
    """Deterministic policy: block-list, per-transfer cap and 24h velocity cap."""

    def __init__(
        self,
        block_amount: Decimal | None = None,
        daily_limit: Decimal | None = None,
    ) -> None:
        if block_amount is None:
            block_amount = Decimal(str(settings.RISK_BLOCK_AMOUNT))
        if daily_limit is None:
            daily_limit = Decimal(str(settings.RISK_DAILY_LIMIT))
        self.block_amount = block_amount
        self.daily_limit = daily_limit

    def assess(self, *, sender, receiver, amount: Decimal) -> RiskDecision:
        from fraud_detection.models import FraudDetectionProfile

        if FraudDetectionProfile.objects.filter(
            user=receiver, risk_level="BLOCKED"
        ).exists():
            return RiskDecision(
                allowed=False,
                score=100,
                reason="Recipient is blocked by compliance.",
                factors=(RECIPIENT_BLOCKED,),
            )

        if amount >= self.block_amount:
            return RiskDecision(
                allowed=False,
                score=90,
                reason=(
                    "Amount exceeds the single-transfer limit of "
                    f"{self.block_amount:,.2f}."
                ),
                factors=(SINGLE_TRANSFER_LIMIT,),
            )

        sent_today = outflow_last_24h(sender)
        if sent_today + amount > self.daily_limit:
            return RiskDecision(
                allowed=False,
                score=80,
                reason=(
                    "Transfer would exceed the 24h spending limit of "
                    f"{self.daily_limit:,.2f}."
                ),
                factors=(DAILY_LIMIT,),
            )

        return RiskDecision(
            allowed=True,
            score=10,
            reason="Within policy limits.",
            factors=(WITHIN_LIMITS,),
        )
