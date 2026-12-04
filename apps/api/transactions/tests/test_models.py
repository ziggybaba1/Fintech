"""Regression tests for the ledger-producing model methods.

These methods previously created ``Transaction`` rows without the required
``amount_in_usd``/``currency``/``balance_before`` fields, so every call raised
``IntegrityError``. They also referenced ``timezone`` without importing it.
"""

from decimal import Decimal

import pytest

from transactions.models import Transaction, Wallet

pytestmark = pytest.mark.django_db


def test_credit_updates_balance_and_writes_ledger_entry(user):
    wallet = Wallet.objects.create(user=user, balance=Decimal("10.00"))

    new_balance = wallet.credit(Decimal("5.25"), description="Payroll")

    assert new_balance == Decimal("15.25")
    wallet.refresh_from_db()
    assert wallet.balance == Decimal("15.25")

    entry = wallet.transactions.get()
    assert entry.amount == Decimal("5.25")
    assert entry.transaction_type == Transaction.CREDIT
    assert entry.status == Transaction.SUCCESS
    assert entry.balance_before == Decimal("10.00")
    assert entry.balance_after == Decimal("15.25")
    assert entry.currency == wallet.currency
    assert entry.amount_in_usd == Decimal("5.25")
    assert entry.description == "Payroll"


def test_debit_updates_balance_and_writes_ledger_entry(user):
    wallet = Wallet.objects.create(user=user, balance=Decimal("10.00"))

    wallet.debit(Decimal("4.00"))

    wallet.refresh_from_db()
    assert wallet.balance == Decimal("6.00")
    entry = wallet.transactions.get()
    assert entry.transaction_type == Transaction.DEBIT
    assert entry.balance_before == Decimal("10.00")
    assert entry.balance_after == Decimal("6.00")


def test_debit_rejects_insufficient_funds(user):
    wallet = Wallet.objects.create(user=user, balance=Decimal("1.00"))

    with pytest.raises(ValueError, match="Insufficient funds"):
        wallet.debit(Decimal("2.00"))

    wallet.refresh_from_db()
    assert wallet.balance == Decimal("1.00")
    assert wallet.transactions.count() == 0


@pytest.mark.parametrize("method", ["credit", "debit"])
def test_non_positive_amounts_are_rejected(user, method):
    wallet = Wallet.objects.create(user=user, balance=Decimal("10.00"))

    with pytest.raises(ValueError, match="greater than zero"):
        getattr(wallet, method)(Decimal("0.00"))


def test_transaction_lifecycle_and_reversal(user):
    wallet = Wallet.objects.create(user=user, balance=Decimal("10.00"))
    wallet.debit(Decimal("3.00"))
    transaction = wallet.transactions.get()
    assert transaction.status == Transaction.SUCCESS

    reversal = transaction.reverse()

    wallet.refresh_from_db()
    transaction.refresh_from_db()
    assert wallet.balance == Decimal("10.00")
    assert transaction.status == Transaction.REVERSED
    assert reversal.transaction_type == Transaction.REVERSAL
    assert reversal.balance_after == Decimal("10.00")

    with pytest.raises(ValueError, match="Only successful"):
        transaction.reverse()


def test_reversing_a_credit_undoes_the_credit(user):
    wallet = Wallet.objects.create(user=user, balance=Decimal("0.00"))
    wallet.credit(Decimal("5.00"))
    credit = wallet.transactions.get()

    credit.reverse()

    wallet.refresh_from_db()
    credit.refresh_from_db()
    assert wallet.balance == Decimal("0.00")
    assert credit.status == Transaction.REVERSED


def test_mark_failed_records_reason(user):
    wallet = Wallet.objects.create(user=user, balance=Decimal("10.00"))
    wallet.debit(Decimal("3.00"))
    transaction = wallet.transactions.get()

    transaction.mark_failed("provider timeout")

    transaction.refresh_from_db()
    assert transaction.status == Transaction.FAILED
    assert "provider timeout" in transaction.description
    assert transaction.completed_at is not None
