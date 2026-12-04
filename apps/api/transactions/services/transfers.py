"""The money-movement use case.

Design notes:
* One database transaction wraps both balance updates and both ledger rows.
* Wallets are locked with ``SELECT ... FOR UPDATE`` in a deterministic order to
  avoid deadlocks between two simultaneous opposite transfers.
* Idempotency is enforced with the transfer reference derived from the
  ``Idempotency-Key`` header, so retries are safe.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction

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
from fraud_detection.policy import RiskPolicy, RuleBasedRiskPolicy
from transactions.models import Transaction, Transfer, Wallet
from transactions.services.wallets import quantize_amount

User = get_user_model()


@dataclass(frozen=True)
class TransferResult:
    transfer: Transfer
    created: bool


class TransferService:
    def __init__(self, risk_policy: RiskPolicy | None = None) -> None:
        self._risk_policy = risk_policy or RuleBasedRiskPolicy()

    @transaction.atomic
    def execute(
        self,
        *,
        sender,
        recipient_email: str,
        amount,
        description: str = "",
        idempotency_key: str | None = None,
    ) -> TransferResult:
        amount = quantize_amount(amount)
        if amount <= 0:
            raise InvalidAmountError()

        recipient = (
            User.objects.filter(email__iexact=recipient_email.strip()).first()
        )
        if recipient is None or not recipient.is_active:
            raise RecipientNotFoundError()
        if recipient.pk == sender.pk:
            raise SelfTransferError()

        reference = (
            f"TRF-{idempotency_key.strip().upper()}"
            if idempotency_key
            else f"TRF-{uuid.uuid4().hex[:20].upper()}"
        )

        existing = (
            Transfer.objects.select_related(
                "sender__user", "receiver__user", "debit_transaction", "credit_transaction"
            )
            .filter(reference=reference)
            .first()
        )
        if existing is not None:
            # Scope the key to the caller: one user's key must never reveal or
            # replay another user's transfer.
            if (
                existing.sender.user_id != sender.pk
                or existing.amount != amount
                or existing.receiver.user_id != recipient.pk
            ):
                raise IdempotencyConflictError()
            return TransferResult(transfer=existing, created=False)

        # Deterministic lock order prevents ABBA deadlocks.
        user_ids = sorted({sender.pk, recipient.pk})
        wallets = {
            wallet.user_id: wallet
            for wallet in Wallet.objects.select_for_update().filter(user_id__in=user_ids)
        }
        sender_wallet = wallets.get(sender.pk)
        recipient_wallet = wallets.get(recipient.pk)
        if sender_wallet is None or recipient_wallet is None:
            raise WalletNotFoundError()
        if not sender_wallet.is_active or not recipient_wallet.is_active:
            raise WalletInactiveError()
        if sender_wallet.currency != recipient_wallet.currency:
            raise CurrencyMismatchError()

        decision = self._risk_policy.assess(
            sender=sender, receiver=recipient, amount=amount
        )
        if not decision.allowed:
            raise RiskBlockedError(decision.reason)

        if sender_wallet.balance < amount:
            raise InsufficientFundsError()

        sender_before = sender_wallet.balance
        recipient_before = recipient_wallet.balance
        sender_wallet.balance = sender_before - amount
        recipient_wallet.balance = recipient_before + amount
        sender_wallet.save(update_fields=["balance", "updated_at"])
        recipient_wallet.save(update_fields=["balance", "updated_at"])

        ledger_description = description or f"Transfer to {recipient.email}"
        debit = Transaction.objects.create(
            wallet=sender_wallet,
            amount=amount,
            transaction_type=Transaction.TRANSFER,
            status=Transaction.SUCCESS,
            balance_before=sender_before,
            balance_after=sender_wallet.balance,
            reference=f"{reference}-D",
            description=ledger_description,
            currency=sender_wallet.currency,
            amount_in_usd=amount,
        )
        credit = Transaction.objects.create(
            wallet=recipient_wallet,
            amount=amount,
            transaction_type=Transaction.TRANSFER,
            status=Transaction.SUCCESS,
            balance_before=recipient_before,
            balance_after=recipient_wallet.balance,
            reference=f"{reference}-C",
            description=description or f"Transfer from {sender.email}",
            currency=recipient_wallet.currency,
            amount_in_usd=amount,
        )

        transfer = Transfer.objects.create(
            sender=sender_wallet,
            receiver=recipient_wallet,
            amount=amount,
            sender_currency=sender_wallet.currency,
            receiver_currency=recipient_wallet.currency,
            exchange_rate=Decimal("1.0"),
            reference=reference,
            debit_transaction=debit,
            credit_transaction=credit,
            status=Transaction.SUCCESS,
        )
        return TransferResult(transfer=transfer, created=True)
