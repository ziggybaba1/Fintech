"""Tests for risk explanations: deterministic, AI, and fallback paths.

No test performs a network call. The LLM adapter is exercised with an injected
HTTP callable, and the service with a fake provider.
"""

from decimal import Decimal

import httpx
import pytest

from fraud_detection.explanation import (
    DeterministicExplainer,
    ExplanationContext,
    ExplanationUnavailable,
    LLMExplainer,
    RiskExplanationService,
    build_llm_explainer,
)
from fraud_detection.policy import (
    DAILY_LIMIT,
    RECIPIENT_BLOCKED,
    SINGLE_TRANSFER_LIMIT,
    WITHIN_LIMITS,
    RiskDecision,
)
from transactions.models import Transaction

pytestmark = pytest.mark.django_db


class FakeProvider:
    def __init__(self, text="Mocked AI explanation.", error=None):
        self.text = text
        self.error = error
        self.calls = []

    def explain(self, context):
        self.calls.append(context)
        if self.error:
            raise self.error
        return self.text


class FakeResponse:
    def __init__(self, payload=None, error=None):
        self.payload = payload
        self.error = error

    def raise_for_status(self):
        if self.error:
            raise self.error

    def json(self):
        return self.payload


def context_for(decision: RiskDecision, amount="50.00") -> ExplanationContext:
    return ExplanationContext(
        amount=Decimal(amount),
        currency="USD",
        decision=decision,
        sent_last_24h=Decimal("0.00"),
        block_amount=Decimal("10000.00"),
        daily_limit=Decimal("25000.00"),
    )


# ---------------------------------------------------------------------------
# Deterministic fallback
# ---------------------------------------------------------------------------


def test_deterministic_explanation_for_allowed_transfer(user, wallet, recipient):
    result = RiskExplanationService(provider=None).preview(
        sender=user, recipient_email=recipient.email, amount="50.00"
    )

    assert result.allowed is True
    assert result.source == "deterministic"
    assert result.factors == (WITHIN_LIMITS,)
    assert "within policy limits" in result.explanation
    assert "$50.00" in result.explanation
    assert Transaction.objects.count() == 0


def test_deterministic_explanation_for_single_transfer_limit(user, wallet, recipient):
    result = RiskExplanationService(provider=None).preview(
        sender=user, recipient_email=recipient.email, amount="10000.00"
    )

    assert result.allowed is False
    assert result.source == "deterministic"
    assert result.factors == (SINGLE_TRANSFER_LIMIT,)
    assert "single-transfer limit" in result.explanation
    assert "No funds were moved." in result.explanation


def test_deterministic_explanation_for_daily_limit(settings, user, wallet, recipient):
    settings.RISK_DAILY_LIMIT = 100.0

    result = RiskExplanationService(provider=None).preview(
        sender=user, recipient_email=recipient.email, amount="150.00"
    )

    assert result.allowed is False
    assert result.factors == (DAILY_LIMIT,)
    assert "24-hour outflow" in result.explanation


def test_deterministic_explanation_for_blocked_recipient(
    user, wallet, recipient
):
    from fraud_detection.models import FraudDetectionProfile

    FraudDetectionProfile.objects.create(user=recipient, risk_level="BLOCKED")

    result = RiskExplanationService(provider=None).preview(
        sender=user, recipient_email=recipient.email, amount="10.00"
    )

    assert result.allowed is False
    assert result.factors == (RECIPIENT_BLOCKED,)
    assert "compliance block list" in result.explanation


def test_deterministic_explainer_handles_unknown_rule():
    explanation = DeterministicExplainer().explain(
        context_for(RiskDecision(False, 70, "Custom rule triggered.", ("custom_rule",)))
    )

    assert "Custom rule triggered." in explanation


# ---------------------------------------------------------------------------
# AI provider integration and fallback
# ---------------------------------------------------------------------------


def test_uses_ai_provider_when_it_returns_text(user, wallet, recipient):
    provider = FakeProvider("The transfer is blocked for testing.")

    result = RiskExplanationService(provider=provider).preview(
        sender=user, recipient_email=recipient.email, amount="10000.00"
    )

    assert result.source == "ai"
    assert result.explanation == "The transfer is blocked for testing."
    assert len(provider.calls) == 1
    assert provider.calls[0].decision.allowed is False


def test_falls_back_when_provider_raises(user, wallet, recipient):
    provider = FakeProvider(error=RuntimeError("provider down"))

    result = RiskExplanationService(provider=provider).preview(
        sender=user, recipient_email=recipient.email, amount="50.00"
    )

    assert result.source == "deterministic"
    assert "within policy limits" in result.explanation


@pytest.mark.parametrize("text", ["", "   ", None])
def test_falls_back_when_provider_returns_empty_text(user, wallet, recipient, text):
    result = RiskExplanationService(provider=FakeProvider(text)).preview(
        sender=user, recipient_email=recipient.email, amount="50.00"
    )

    assert result.source == "deterministic"
    assert result.explanation


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def test_ai_is_disabled_by_default(settings):
    settings.AI_EXPLANATIONS_ENABLED = False

    assert build_llm_explainer() is None


def test_incomplete_config_falls_back_to_none(settings):
    settings.AI_EXPLANATIONS_ENABLED = True
    settings.LLM_API_KEY = "key"
    settings.LLM_BASE_URL = ""
    settings.LLM_MODEL = ""

    assert build_llm_explainer() is None


def test_complete_config_builds_adapter(settings):
    settings.AI_EXPLANATIONS_ENABLED = True
    settings.LLM_API_KEY = "key"
    settings.LLM_BASE_URL = "https://llm.example/v1"
    settings.LLM_MODEL = "test-model"

    explainer = build_llm_explainer()

    assert isinstance(explainer, LLMExplainer)


# ---------------------------------------------------------------------------
# LLM adapter (HTTP mocked, no network)
# ---------------------------------------------------------------------------


def test_llm_adapter_sends_safe_prompt_and_parses_response():
    calls = {}

    def fake_post(url, **kwargs):
        calls["url"] = url
        calls["headers"] = kwargs["headers"]
        calls["json"] = kwargs["json"]
        calls["timeout"] = kwargs["timeout"]
        return FakeResponse(
            {"choices": [{"message": {"content": "  The transfer was blocked.  "}}]}
        )

    explainer = LLMExplainer(
        api_key="secret",
        base_url="https://llm.example/v1/",
        model="test-model",
        timeout=2.5,
        post=fake_post,
    )
    text = explainer.explain(
        context_for(RiskDecision(False, 90, "Over limit.", (SINGLE_TRANSFER_LIMIT,)))
    )

    assert text == "The transfer was blocked."
    assert calls["url"] == "https://llm.example/v1/chat/completions"
    assert calls["headers"]["Authorization"] == "Bearer secret"
    assert calls["timeout"] == 2.5
    assert calls["json"]["model"] == "test-model"
    assert calls["json"]["messages"][0]["role"] == "system"
    assert "never change it" in calls["json"]["messages"][0]["content"]
    user_prompt = calls["json"]["messages"][1]["content"]
    assert "@" not in user_prompt  # no emails / PII
    assert "single_transfer_limit" in user_prompt


def test_llm_adapter_wraps_http_errors():
    explainer = LLMExplainer(
        api_key="secret",
        base_url="https://llm.example/v1",
        model="test-model",
        post=lambda *args, **kwargs: FakeResponse(
            error=httpx.ConnectError("boom")
        ),
    )

    with pytest.raises(ExplanationUnavailable, match="request failed"):
        explainer.explain(context_for(RiskDecision(True, 10, "Within limits.")))


def test_llm_adapter_rejects_bad_payload_shapes():
    explainer = LLMExplainer(
        api_key="secret",
        base_url="https://llm.example/v1",
        model="test-model",
        post=lambda *args, **kwargs: FakeResponse({"choices": []}),
    )

    with pytest.raises(ExplanationUnavailable, match="response shape"):
        explainer.explain(context_for(RiskDecision(True, 10, "Within limits.")))


class BadJsonResponse:
    def raise_for_status(self):
        return None

    def json(self):
        raise ValueError("not json")


def test_llm_adapter_rejects_non_json_response():
    explainer = LLMExplainer(
        api_key="secret",
        base_url="https://llm.example/v1",
        model="test-model",
        post=lambda *args, **kwargs: BadJsonResponse(),
    )

    with pytest.raises(ExplanationUnavailable, match="valid JSON"):
        explainer.explain(context_for(RiskDecision(True, 10, "Within limits.")))


def test_llm_adapter_rejects_non_string_content():
    explainer = LLMExplainer(
        api_key="secret",
        base_url="https://llm.example/v1",
        model="test-model",
        post=lambda *args, **kwargs: FakeResponse(
            {"choices": [{"message": {"content": {"text": "no"}}}]}
        ),
    )

    with pytest.raises(ExplanationUnavailable, match="empty"):
        explainer.explain(context_for(RiskDecision(True, 10, "Within limits.")))


def test_llm_adapter_rejects_empty_content():
    explainer = LLMExplainer(
        api_key="secret",
        base_url="https://llm.example/v1",
        model="test-model",
        post=lambda *args, **kwargs: FakeResponse(
            {"choices": [{"message": {"content": "   "}}]}
        ),
    )

    with pytest.raises(ExplanationUnavailable, match="empty"):
        explainer.explain(context_for(RiskDecision(True, 10, "Within limits.")))


def test_llm_adapter_requires_configuration():
    with pytest.raises(ValueError):
        LLMExplainer(api_key="", base_url="https://llm.example", model="m")
