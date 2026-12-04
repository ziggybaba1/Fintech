"""Contract tests for registration, login, token refresh and profile."""

import pytest
from rest_framework import status

from transactions.models import Wallet
from users.models import CustomUser

pytestmark = pytest.mark.django_db

REGISTER_URL = "/api/v1/auth/register/"
LOGIN_URL = "/api/v1/auth/login/"
REFRESH_URL = "/api/v1/auth/refresh/"
PROFILE_URL = "/api/v1/profile/"


def register_payload(**overrides):
    payload = {
        "email": "new.user@example.com",
        "password": "Str0ngPass!23",
        "password_confirm": "Str0ngPass!23",
        "first_name": "New",
        "last_name": "User",
        "terms_accepted": True,
    }
    payload.update(overrides)
    return payload


def test_register_creates_user_wallet_and_tokens(api_client):
    response = api_client.post(REGISTER_URL, register_payload(), format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["user"]["email"] == "new.user@example.com"
    assert response.data["tokens"]["access"]
    assert response.data["tokens"]["refresh"]

    user = CustomUser.objects.get(email="new.user@example.com")
    assert user.check_password("Str0ngPass!23")
    assert Wallet.objects.filter(user=user).exists()


def test_register_rejects_duplicate_email(api_client, user):
    response = api_client.post(
        REGISTER_URL, register_payload(email=user.email.upper()), format="json"
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data["code"] == "user_already_exists"


def test_register_rejects_password_mismatch(api_client):
    response = api_client.post(
        REGISTER_URL, register_payload(password_confirm="SomethingElse!23"), format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "password_confirm" in response.data


def test_register_requires_terms(api_client):
    response = api_client.post(
        REGISTER_URL, register_payload(terms_accepted=False), format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "terms_accepted" in response.data


def test_register_rejects_weak_password(api_client):
    response = api_client.post(
        REGISTER_URL,
        register_payload(password="password", password_confirm="password"),
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "password" in response.data


def test_login_returns_working_access_token(api_client, user):
    response = api_client.post(
        LOGIN_URL, {"email": user.email, "password": "S3curePass!23"}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK
    access = response.data["tokens"]["access"]

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    profile = api_client.get(PROFILE_URL)

    assert profile.status_code == status.HTTP_200_OK
    assert profile.data["email"] == user.email


def test_login_is_case_insensitive_on_email(api_client, user):
    response = api_client.post(
        LOGIN_URL, {"email": user.email.upper(), "password": "S3curePass!23"}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK


@pytest.mark.parametrize(
    "email,password",
    [
        ("ada@example.com", "wrong-password"),
        ("unknown@example.com", "S3curePass!23"),
    ],
)
def test_login_uses_generic_error(api_client, user, email, password):
    response = api_client.post(
        LOGIN_URL, {"email": email, "password": password}, format="json"
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.data["detail"] == "Invalid credentials."


def test_login_rejects_inactive_user(api_client, user):
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = api_client.post(
        LOGIN_URL, {"email": user.email, "password": "S3curePass!23"}, format="json"
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_profile_requires_authentication(anonymous_client):
    response = anonymous_client.get(PROFILE_URL)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_profile_can_be_updated_but_not_email(auth_client, user):
    response = auth_client.patch(
        PROFILE_URL,
        {"first_name": "Augusta", "email": "hacker@example.com"},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["first_name"] == "Augusta"
    assert response.data["email"] == user.email


def test_refresh_token_returns_new_access_token(api_client, user):
    login = api_client.post(
        LOGIN_URL, {"email": user.email, "password": "S3curePass!23"}, format="json"
    )
    refresh = login.data["tokens"]["refresh"]

    response = api_client.post(REFRESH_URL, {"refresh": refresh}, format="json")

    assert response.status_code == status.HTTP_200_OK
    assert "access" in response.data
