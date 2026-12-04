"""Wallet lifecycle and sandbox funding."""

from __future__ import annotations

import uuid
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import transaction

from common.exceptions import InvalidAmountError, SandboxTopUpDisabledError
from transactions.models import Transaction, Wallet

CENT = Decimal("0.01")


def quantize_amount(amount) -> Decimal:
    """Normalise money to two decimal places, half-up."""
    return Decimal(amount).quantize(CENT, rounding=ROUND_HALF_UP)


class WalletService:
    """Wallet operations that do not involve a counterparty."""

    def open_wallet(self, user) -> Wallet:
        """Idempotently provision the wallet owned by ``user``."""
        wallet, _ = Wallet.objects.get_or_create(user=user)
        return wallet

    @transaction.atomic
    def top_up(self, user, amount) -> Wallet:
        """Credit a wallet in sandbox mode (no external processor involved).

        This exists so the demo dashboard can be exercised end-to-end. It is
        disabled with ``SANDBOX_TOPUP_ENABLED=false`` in production.
        """
        if not settings.SANDBOX_TOPUP_ENABLED:
            raise SandboxTopUpDisabledError()

        amount = quantize_amount(amount)
        if amount <= 0:
            raise InvalidAmountError()

        # Users created outside the registration flow (e.g. admin) may not have
        # a wallet yet; provisioning inside the transaction is safe.
        self.open_wallet(user)
        wallet = Wallet.objects.select_for_update().get(user=user)
        balance_before = wallet.balance
        wallet.balance = quantize_amount(balance_before + amount)
        wallet.save(update_fields=["balance", "updated_at"])

        Transaction.objects.create(
            wallet=wallet,
            amount=amount,
            transaction_type=Transaction.CREDIT,
            status=Transaction.SUCCESS,
            balance_before=balance_before,
            balance_after=wallet.balance,
            reference=f"TOPUP-{uuid.uuid4().hex[:16]}",
            description="Sandbox top-up",
            currency=wallet.currency,
            amount_in_usd=amount,
        )
        return wallet
