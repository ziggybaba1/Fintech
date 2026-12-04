"""Translate domain errors into consistent RFC-7807-style API responses.

Keeping the mapping here means views stay thin and the domain layer stays free
of HTTP concerns (Dependency Inversion at the boundary).
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from common.exceptions import (
    DomainError,
    InsufficientFundsError,
    InvalidAmountError,
    RecipientNotFoundError,
    RiskBlockedError,
    SandboxTopUpDisabledError,
    SelfTransferError,
    UserAlreadyExistsError,
    WalletInactiveError,
    WalletNotFoundError,
)

_STATUS_BY_ERROR = {
    UserAlreadyExistsError: status.HTTP_409_CONFLICT,
    WalletNotFoundError: status.HTTP_404_NOT_FOUND,
    RecipientNotFoundError: status.HTTP_404_NOT_FOUND,
    WalletInactiveError: status.HTTP_409_CONFLICT,
    SelfTransferError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InvalidAmountError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    InsufficientFundsError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    RiskBlockedError: status.HTTP_403_FORBIDDEN,
    SandboxTopUpDisabledError: status.HTTP_403_FORBIDDEN,
}


def api_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response(
            {"detail": exc.message, "code": exc.code},
            status=_STATUS_BY_ERROR.get(type(exc), status.HTTP_400_BAD_REQUEST),
        )
    return exception_handler(exc, context)
