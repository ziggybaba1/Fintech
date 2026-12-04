"""Unit tests for the transfer use case (no HTTP layer involved)."""

from decimal import Decimal

import pytest

from common.exceptions import (
    CurrencyMismatchError,
    IdempotencyConflictError,
    InsufficientFundsError,
    InvalidAmountError,
    RecipientNotFoundError,
    RiskBlockedError,
    SelfTransferError,
    WalletInactiveError,
    WalletNotFoundError,
)
from fraud_detection.policy import RiskDecision
from transactions.models import Transaction, Transfer, Wallet
from transactions.services import TransferService
from users.models import CustomUser

pytestmark = pytest.mark.django_db


class DenyAllPolicy:
    """Test double proving the service depends on the port, not the rules."""

    def assess(self, *, sender, receiver, amount):
        return RiskDecision(allowed=False, score=100, reason="Denied by test policy")


def test_transfer_moves_money_and_writes_both_ledger_entries(user, wallet, recipient):
    result = TransferService().execute(
        sender=user,
        recipient_email=recipient.email,
        amount=Decimal("125.50"),
        description="Rent split",
    )

    assert result.created is True
    assert result.transfer.amount == Decimal("125.50")
    assert result.transfer.status == Transaction.SUCCESS

    sender_wallet = Wallet.objects.get(user=user)
    recipient_wallet = Wallet.objects.get(user=recipient)
    assert sender_wallet.balance == Decimal("374.50")
    assert recipient_wallet.balance == Decimal("125.50")

    assert Transaction.objects.filter(wallet=sender_wallet).count() == 1
    assert Transaction.objects.filter(wallet=recipient_wallet).count() == 1
    debit = result.transfer.debit_transaction
    credit = result.transfer.credit_transaction
    assert debit.balance_before == Decimal("500.00")
    assert debit.balance_after == Decimal("374.50")
    assert credit.balance_before == Decimal("0.00")
    assert credit.balance_after == Decimal("125.50")
    assert debit.description == "Rent split"


def test_transfer_rolls_back_when_funds_are_insufficient(user, wallet, recipient):
    with pytest.raises(InsufficientFundsError):
        TransferService().execute(
            sender=user, recipient_email=recipient.email, amount=Decimal("500.01")
        )

    assert Wallet.objects.get(user=user).balance == Decimal("500.00")
    assert Wallet.objects.get(user=recipient).balance == Decimal("0.00")
    assert Transfer.objects.count() == 0
    assert Transaction.objects.count() == 0


def test_transfer_rejects_self_transfer(user, wallet):
    with pytest.raises(SelfTransferError):
        TransferService().execute(
            sender=user, recipient_email=user.email, amount=Decimal("10.00")
        )


def test_transfer_rejects_unknown_recipient(user, wallet):
    with pytest.raises(RecipientNotFoundError):
        TransferService().execute(
            sender=user, recipient_email="ghost@example.com", amount=Decimal("10.00")
        )


def test_transfer_rejects_inactive_wallet(user, wallet, recipient):
    wallet.is_active = False
    wallet.save(update_fields=["is_active"])

    with pytest.raises(WalletInactiveError):
        TransferService().execute(
            sender=user, recipient_email=recipient.email, amount=Decimal("10.00")
        )


def test_transfer_requires_both_wallets(user, recipient):
    stranger = CustomUser.objects.create_user(
        email="stranger@example.com", password="S3curePass!23"
    )
    # The sender has a wallet (fixture); the stranger never got one.

    with pytest.raises(WalletNotFoundError):
        TransferService().execute(
            sender=user, recipient_email=stranger.email, amount=Decimal("10.00")
        )


def test_transfer_rejects_currency_mismatch(user, wallet, recipient):
    recipient_wallet = Wallet.objects.get(user=recipient)
    recipient_wallet.currency = "EUR"
    recipient_wallet.save(update_fields=["currency"])

    with pytest.raises(CurrencyMismatchError):
        TransferService().execute(
            sender=user, recipient_email=recipient.email, amount=Decimal("10.00")
        )


def test_transfer_rejects_non_positive_amount(user, wallet, recipient):
    with pytest.raises(InvalidAmountError):
        TransferService().execute(
            sender=user, recipient_email=recipient.email, amount=Decimal("-10.00")
        )


def test_risk_policy_can_block_a_transfer(user, wallet, recipient):
    service = TransferService(risk_policy=DenyAllPolicy())

    with pytest.raises(RiskBlockedError, match="Denied by test policy"):
        service.execute(
            sender=user, recipient_email=recipient.email, amount=Decimal("10.00")
        )

    assert Wallet.objects.get(user=user).balance == Decimal("500.00")
    assert Transfer.objects.count() == 0


def test_idempotency_key_replays_the_same_transfer(user, wallet, recipient):
    service = TransferService()
    first = service.execute(
        sender=user,
        recipient_email=recipient.email,
        amount=Decimal("20.00"),
        idempotency_key="payroll-42",
    )
    second = service.execute(
        sender=user,
        recipient_email=recipient.email,
        amount=Decimal("20.00"),
        idempotency_key="PAYROLL-42",
    )

    assert first.created is True
    assert second.created is False
    assert second.transfer.pk == first.transfer.pk
    assert Transfer.objects.count() == 1
    assert Wallet.objects.get(user=user).balance == Decimal("480.00")


def test_idempotency_key_is_scoped_to_the_sender(user, wallet, recipient):
    service = TransferService()
    service.execute(
        sender=user,
        recipient_email=recipient.email,
        amount=Decimal("20.00"),
        idempotency_key="shared-key",
    )
    other = CustomUser.objects.create_user(
        email="other@example.com", password="S3curePass!23"
    )
    Wallet.objects.create(user=other, balance=Decimal("100.00"))

    with pytest.raises(IdempotencyConflictError):
        service.execute(
            sender=other,
            recipient_email=recipient.email,
            amount=Decimal("20.00"),
            idempotency_key="shared-key",
        )


def test_reusing_idempotency_key_with_other_payload_conflicts(user, wallet, recipient):
    service = TransferService()
    service.execute(
        sender=user,
        recipient_email=recipient.email,
        amount=Decimal("20.00"),
        idempotency_key="unique-key",
    )

    with pytest.raises(IdempotencyConflictError):
        service.execute(
            sender=user,
            recipient_email=recipient.email,
            amount=Decimal("21.00"),
            idempotency_key="unique-key",
        )
