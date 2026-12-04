"""Tests for the default risk policy and its configurable thresholds."""

from decimal import Decimal

import pytest

from fraud_detection.models import FraudDetectionProfile
from fraud_detection.policy import RuleBasedRiskPolicy
from transactions.models import Transaction, Wallet

pytestmark = pytest.mark.django_db


def make_wallet(user, balance="100.00"):
    return Wallet.objects.create(user=user, balance=Decimal(balance))


def test_allows_transfer_within_limits(user):
    wallet = make_wallet(user)
    recipient = user.__class__.objects.create_user(
        email="recv@example.com", password="S3curePass!23"
    )
    make_wallet(recipient)

    decision = RuleBasedRiskPolicy().assess(
        sender=user, receiver=recipient, amount=Decimal("50.00")
    )

    assert decision.allowed is True
    assert wallet.balance == Decimal("100.00")


def test_blocks_amount_at_single_transfer_cap(user, recipient):
    policy = RuleBasedRiskPolicy(block_amount=Decimal("1000.00"))

    decision = policy.assess(
        sender=user, receiver=recipient, amount=Decimal("1000.00")
    )

    assert decision.allowed is False
    assert decision.score == 90
    assert "single-transfer limit" in decision.reason


def test_blocks_when_daily_limit_would_be_exceeded(user, wallet, recipient):
    Transaction.objects.create(
        wallet=wallet,
        amount=Decimal("900.00"),
        transaction_type=Transaction.DEBIT,
        status=Transaction.SUCCESS,
        balance_before=Decimal("1000.00"),
        balance_after=Decimal("100.00"),
        reference="SEED-DEBIT",
        currency=wallet.currency,
        amount_in_usd=Decimal("900.00"),
    )

    decision = RuleBasedRiskPolicy(daily_limit=Decimal("1000.00")).assess(
        sender=user, receiver=recipient, amount=Decimal("200.00")
    )

    assert decision.allowed is False
    assert decision.score == 80
    assert "24h spending limit" in decision.reason


def test_blocks_blacklisted_recipient(user, recipient):
    FraudDetectionProfile.objects.create(user=recipient, risk_level="BLOCKED")

    decision = RuleBasedRiskPolicy().assess(
        sender=user, receiver=recipient, amount=Decimal("10.00")
    )

    assert decision.allowed is False
    assert decision.score == 100
    assert "blocked by compliance" in decision.reason
