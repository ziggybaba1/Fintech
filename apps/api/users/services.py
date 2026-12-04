"""Application services for the users bounded context."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from common.exceptions import UserAlreadyExistsError
from transactions.services.wallets import WalletService

User = get_user_model()


class UserRegistrationService:
    """Creates a user and their wallet as one atomic operation."""

    @transaction.atomic
    def register(
        self,
        *,
        email: str,
        password: str,
        first_name: str = "",
        last_name: str = "",
        phone_number: str | None = None,
        terms_accepted: bool = False,
    ):
        email = email.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise UserAlreadyExistsError()

        try:
            user = User.objects.create_user(
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                phone_number=phone_number or None,
                terms_accepted=terms_accepted,
            )
        except IntegrityError as exc:  # concurrent registration / unique email
            raise UserAlreadyExistsError() from exc

        WalletService().open_wallet(user)
        return user
