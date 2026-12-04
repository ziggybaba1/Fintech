"""Shared pytest fixtures for the API test suite."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from transactions.models import Wallet
from users.models import CustomUser

PASSWORD = "S3curePass!23"


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user(db) -> CustomUser:
    return CustomUser.objects.create_user(
        email="ada@example.com",
        password=PASSWORD,
        first_name="Ada",
        last_name="Lovelace",
        terms_accepted=True,
    )


@pytest.fixture
def wallet(user) -> Wallet:
    return Wallet.objects.create(user=user, balance=Decimal("500.00"))


@pytest.fixture
def recipient(db) -> CustomUser:
    user = CustomUser.objects.create_user(
        email="grace@example.com", password=PASSWORD, first_name="Grace"
    )
    Wallet.objects.create(user=user, balance=Decimal("0.00"))
    return user


@pytest.fixture
def auth_client(api_client, user, wallet) -> APIClient:
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def anonymous_client(db) -> APIClient:
    return APIClient()
