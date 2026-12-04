"""Framework-agnostic domain errors shared across bounded contexts."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for errors that represent a broken business rule.

    Deliberately free of any Django/DRF import so the service layer can be unit
    tested (and reused) without a web framework.
    """

    code = "domain_error"
    message = "A domain rule was violated."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)


class UserAlreadyExistsError(DomainError):
    code = "user_already_exists"
    message = "A user with this email already exists."


class WalletNotFoundError(DomainError):
    code = "wallet_not_found"
    message = "Wallet not found."


class WalletInactiveError(DomainError):
    code = "wallet_inactive"
    message = "This wallet is not active."


class SelfTransferError(DomainError):
    code = "self_transfer"
    message = "Sender and recipient must be different users."


class RecipientNotFoundError(DomainError):
    code = "recipient_not_found"
    message = "Recipient not found."


class InsufficientFundsError(DomainError):
    code = "insufficient_funds"
    message = "Insufficient funds for this transfer."


class RiskBlockedError(DomainError):
    code = "risk_blocked"
    message = "This transfer was blocked by the risk engine."


class CurrencyMismatchError(DomainError):
    code = "currency_mismatch"
    message = "Sender and recipient wallets must use the same currency."


class IdempotencyConflictError(DomainError):
    code = "idempotency_conflict"
    message = "This idempotency key was already used with a different payload."


class SandboxTopUpDisabledError(DomainError):
    code = "sandbox_topup_disabled"
    message = "Sandbox top-ups are disabled in this environment."


class InvalidAmountError(DomainError):
    code = "invalid_amount"
    message = "Amount must be greater than zero."
