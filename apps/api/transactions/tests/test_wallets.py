"""Tests for wallet provisioning and sandbox funding."""

from decimal import Decimal

import pytest

from common.exceptions import InvalidAmountError, SandboxTopUpDisabledError
from transactions.models import Transaction, Wallet
from transactions.services import WalletService

pytestmark = pytest.mark.django_db


def test_open_wallet_is_idempotent(user):
    service = WalletService()

    first = service.open_wallet(user)
    second = service.open_wallet(user)

    assert first.pk == second.pk
    assert Wallet.objects.filter(user=user).count() == 1


def test_top_up_increases_balance_and_writes_ledger(user, wallet):
    result = WalletService().top_up(user, Decimal("250.00"))

    assert result.pk == wallet.pk
    result.refresh_from_db()
    assert result.balance == Decimal("750.00")

    entry = Transaction.objects.get(wallet=wallet)
    assert entry.transaction_type == Transaction.CREDIT
    assert entry.amount == Decimal("250.00")
    assert entry.amount_in_usd == Decimal("250.00")


def test_top_up_provisions_a_missing_wallet(user):
    result = WalletService().top_up(user, Decimal("10.00"))

    assert Wallet.objects.filter(user=user).count() == 1
    assert result.balance == Decimal("10.00")


def test_top_up_rounds_to_cents(user, wallet):
    WalletService().top_up(user, Decimal("10.005"))

    wallet.refresh_from_db()
    assert wallet.balance == Decimal("510.01")


def test_top_up_can_be_disabled(settings, user, wallet):
    settings.SANDBOX_TOPUP_ENABLED = False

    with pytest.raises(SandboxTopUpDisabledError):
        WalletService().top_up(user, Decimal("10.00"))

    wallet.refresh_from_db()
    assert wallet.balance == Decimal("500.00")


def test_top_up_rejects_zero_amount(user, wallet):
    with pytest.raises(InvalidAmountError):
        WalletService().top_up(user, Decimal("0.00"))
