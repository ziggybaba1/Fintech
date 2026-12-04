"""HTTP contract tests for POST /api/v1/risk/explain/."""

from decimal import Decimal
from unittest.mock import patch

import pytest
from rest_framework import status

from transactions.models import Transaction, Wallet

pytestmark = pytest.mark.django_db

RISK_URL = "/api/v1/risk/explain/"


class FakeProvider:
    def __init__(self, text="Mocked AI explanation.", error=None):
        self.text = text
        self.error = error

    def explain(self, context):
        if self.error:
            raise self.error
        return self.text


def test_risk_explain_requires_authentication(anonymous_client, recipient):
    response = anonymous_client.post(
        RISK_URL,
        {"recipient_email": recipient.email, "amount": "10.00"},
        format="json",
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_risk_explain_returns_deterministic_explanation(
    auth_client, user, wallet, recipient
):
    response = auth_client.post(
        RISK_URL,
        {"recipient_email": recipient.email, "amount": "50.00"},
        format="json",
    )

    body = response.json()
    assert response.status_code == status.HTTP_200_OK
    assert body["allowed"] is True
    assert body["source"] == "deterministic"
    assert body["factors"] == ["within_limits"]
    assert "within policy limits" in body["explanation"]

    # Previewing a decision must never move money or write a ledger entry.
    assert Wallet.objects.get(user=user).balance == Decimal("500.00")
    assert Transaction.objects.count() == 0


def test_risk_explain_returns_blocked_decision(auth_client, wallet, recipient):
    response = auth_client.post(
        RISK_URL,
        {"recipient_email": recipient.email, "amount": "10000.00"},
        format="json",
    )

    body = response.json()
    assert response.status_code == status.HTTP_200_OK
    assert body["allowed"] is False
    assert body["score"] == 90
    assert body["factors"] == ["single_transfer_limit"]
    assert "single-transfer limit" in body["explanation"]


def test_risk_explain_uses_ai_provider_when_available(auth_client, wallet, recipient):
    provider = FakeProvider("This is the mocked AI explanation.")

    with patch(
        "fraud_detection.explanation.build_llm_explainer", return_value=provider
    ):
        response = auth_client.post(
            RISK_URL,
            {"recipient_email": recipient.email, "amount": "50.00"},
            format="json",
        )

    body = response.json()
    assert body["source"] == "ai"
    assert body["explanation"] == "This is the mocked AI explanation."


def test_risk_explain_falls_back_when_ai_provider_fails(
    auth_client, wallet, recipient
):
    provider = FakeProvider(error=RuntimeError("provider down"))

    with patch(
        "fraud_detection.explanation.build_llm_explainer", return_value=provider
    ):
        response = auth_client.post(
            RISK_URL,
            {"recipient_email": recipient.email, "amount": "50.00"},
            format="json",
        )

    body = response.json()
    assert body["source"] == "deterministic"
    assert "within policy limits" in body["explanation"]


def test_risk_explain_daily_limit(auth_client, wallet, recipient, settings):
    settings.RISK_DAILY_LIMIT = 100.0

    response = auth_client.post(
        RISK_URL,
        {"recipient_email": recipient.email, "amount": "150.00"},
        format="json",
    )

    body = response.json()
    assert body["allowed"] is False
    assert body["factors"] == ["daily_limit"]


def test_risk_explain_unknown_recipient(auth_client, wallet):
    response = auth_client.post(
        RISK_URL,
        {"recipient_email": "ghost@example.com", "amount": "10.00"},
        format="json",
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["code"] == "recipient_not_found"


def test_risk_explain_rejects_self_transfer(auth_client, user, wallet):
    response = auth_client.post(
        RISK_URL,
        {"recipient_email": user.email, "amount": "10.00"},
        format="json",
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert response.json()["code"] == "self_transfer"


def test_risk_explain_rejects_invalid_amount(auth_client, wallet, recipient):
    response = auth_client.post(
        RISK_URL,
        {"recipient_email": recipient.email, "amount": "0.00"},
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
