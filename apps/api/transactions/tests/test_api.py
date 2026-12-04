"""HTTP contract tests for the versioned wallet and transfer endpoints."""

from decimal import Decimal

import pytest
from rest_framework import status

from transactions.models import Transaction, Transfer, Wallet

pytestmark = pytest.mark.django_db

WALLET_URL = "/api/v1/wallets/me/"
TOPUP_URL = "/api/v1/wallets/me/top-up/"
TRANSFERS_URL = "/api/v1/transfers/"
TRANSACTIONS_URL = "/api/v1/transactions/"


def test_endpoints_require_authentication(anonymous_client):
    assert anonymous_client.get(WALLET_URL).status_code == status.HTTP_401_UNAUTHORIZED
    assert anonymous_client.get(TRANSFERS_URL).status_code == status.HTTP_401_UNAUTHORIZED
    assert (
        anonymous_client.get(TRANSACTIONS_URL).status_code == status.HTTP_401_UNAUTHORIZED
    )


def test_wallet_endpoint_returns_balance(auth_client, wallet):
    response = auth_client.get(WALLET_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["balance"] == "500.00"
    assert response.data["currency"] == "USD"


def test_top_up_endpoint_funds_wallet(auth_client, wallet):
    response = auth_client.post(TOPUP_URL, {"amount": "100.00"}, format="json")

    assert response.status_code == status.HTTP_200_OK
    assert response.data["balance"] == "600.00"


def test_top_up_rejects_invalid_amount(auth_client, wallet):
    response = auth_client.post(TOPUP_URL, {"amount": "-5.00"}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_transfer_endpoint_creates_transfer(auth_client, user, wallet, recipient):
    response = auth_client.post(
        TRANSFERS_URL,
        {
            "recipient_email": recipient.email,
            "amount": "75.25",
            "description": "Dinner",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["receiver_email"] == recipient.email
    assert response.data["amount"] == "75.25"

    assert Wallet.objects.get(user=user).balance == Decimal("424.75")
    assert Wallet.objects.get(user=recipient).balance == Decimal("75.25")
    assert Transfer.objects.count() == 1


def test_transfer_endpoint_enforces_idempotency_header(
    auth_client, user, wallet, recipient
):
    payload = {"recipient_email": recipient.email, "amount": "10.00"}
    headers = {"HTTP_IDEMPOTENCY_KEY": "checkout-123"}

    first = auth_client.post(TRANSFERS_URL, payload, format="json", **headers)
    second = auth_client.post(TRANSFERS_URL, payload, format="json", **headers)

    assert first.status_code == status.HTTP_201_CREATED
    assert second.status_code == status.HTTP_200_OK
    assert second["X-Idempotent-Replay"] == "true"
    assert second.data["id"] == first.data["id"]
    assert Wallet.objects.get(user=user).balance == Decimal("490.00")


def test_transfer_endpoint_maps_insufficient_funds(auth_client, wallet, recipient):
    response = auth_client.post(
        TRANSFERS_URL,
        {"recipient_email": recipient.email, "amount": "999.00"},
        format="json",
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert response.data["code"] == "insufficient_funds"


def test_transfer_endpoint_maps_risk_block(auth_client, wallet, recipient):
    response = auth_client.post(
        TRANSFERS_URL,
        {"recipient_email": recipient.email, "amount": "10000.00"},
        format="json",
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.data["code"] == "risk_blocked"


def test_transfer_endpoint_maps_self_transfer(auth_client, user, wallet):
    response = auth_client.post(
        TRANSFERS_URL,
        {"recipient_email": user.email, "amount": "10.00"},
        format="json",
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert response.data["code"] == "self_transfer"


def test_ledger_history_is_scoped_to_the_requesting_user(
    auth_client, user, wallet, recipient
):
    auth_client.post(
        TRANSFERS_URL,
        {"recipient_email": recipient.email, "amount": "40.00"},
        format="json",
    )

    sender_history = auth_client.get(TRANSACTIONS_URL)
    assert sender_history.status_code == status.HTTP_200_OK
    assert sender_history.data["count"] == 1
    assert sender_history.data["results"][0]["transaction_type"] == Transaction.TRANSFER
    assert sender_history.data["results"][0]["description"]

    # The recipient sees only their own credit row.
    auth_client.force_authenticate(user=recipient)
    recipient_history = auth_client.get(TRANSACTIONS_URL)
    assert recipient_history.data["count"] == 1
    assert recipient_history.data["results"][0]["balance_after"] == "40.00"


def test_ledger_history_can_be_filtered_by_status(auth_client, wallet, recipient):
    auth_client.post(
        TRANSFERS_URL,
        {"recipient_email": recipient.email, "amount": "5.00"},
        format="json",
    )

    response = auth_client.get(TRANSACTIONS_URL, {"status": "failed"})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 0


def test_transfer_list_returns_sent_transfers(auth_client, wallet, recipient):
    auth_client.post(
        TRANSFERS_URL,
        {"recipient_email": recipient.email, "amount": "5.00"},
        format="json",
    )

    response = auth_client.get(TRANSFERS_URL)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
    assert response.data["results"][0]["reference"].startswith("TRF-")


def test_health_endpoint(api_client):
    response = api_client.get("/api/health/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok", "database": "ok"}


def test_openapi_schema_is_available(api_client):
    response = api_client.get("/api/schema/")

    assert response.status_code == status.HTTP_200_OK
    assert b"Sentinel Payments API" in response.content
