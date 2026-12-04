"""Natural-language explanations for risk decisions.

The rule engine is the source of truth: it decides whether a transfer is
allowed. This module only explains that decision.

* ``DeterministicExplainer`` always works and needs no network or API key.
* ``LLMExplainer`` is an optional adapter for any OpenAI-compatible chat
  completions API. If it is disabled, misconfigured, slow, or returns an
  unusable response, the service silently falls back to the deterministic text.

No personally identifying data is sent to the LLM: only amounts, limits, the
decision, and stable rule factors.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

import httpx
from django.conf import settings
from django.contrib.auth import get_user_model

from common.exceptions import (
    InvalidAmountError,
    RecipientNotFoundError,
    SelfTransferError,
)
from fraud_detection.policy import (
    DAILY_LIMIT,
    RECIPIENT_BLOCKED,
    SINGLE_TRANSFER_LIMIT,
    RiskDecision,
    RiskPolicy,
    RuleBasedRiskPolicy,
    outflow_last_24h,
)
from transactions.services.wallets import quantize_amount

logger = logging.getLogger(__name__)
User = get_user_model()

MAX_EXPLANATION_CHARS = 600

SYSTEM_PROMPT = (
    "You explain a payments risk decision to the sender. "
    "The decision is final: never change it, contradict it, or suggest ways to "
    "bypass limits. Write two or three short sentences in plain English using "
    "only the facts provided. Do not invent numbers, do not give financial "
    "advice, and do not include personal data."
)


@dataclass(frozen=True)
class ExplanationContext:
    amount: Decimal
    currency: str
    decision: RiskDecision
    sent_last_24h: Decimal
    block_amount: Decimal
    daily_limit: Decimal


@dataclass(frozen=True)
class RiskExplanation:
    allowed: bool
    score: int
    reason: str
    factors: tuple[str, ...]
    explanation: str
    source: str  # "ai" | "deterministic"


class ExplanationUnavailable(Exception):
    """Raised by a provider when it cannot produce usable text."""


class ExplanationProvider(Protocol):
    def explain(self, context: ExplanationContext) -> str: ...


_CURRENCY_SYMBOLS = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "NGN": "₦",
    "KES": "KSh ",
    "GHS": "GH₵ ",
}


def format_amount(amount: Decimal, currency: str) -> str:
    prefix = _CURRENCY_SYMBOLS.get(currency, f"{currency} ")
    return f"{prefix}{amount:,.2f}"


class DeterministicExplainer:
    """Template-based explanation used whenever AI is unavailable."""

    def explain(self, context: ExplanationContext) -> str:
        decision = context.decision
        amount = format_amount(context.amount, context.currency)

        if decision.allowed:
            projected = format_amount(
                context.sent_last_24h + context.amount, context.currency
            )
            return (
                f"This {amount} transfer is within policy limits. It is below the "
                f"{format_amount(context.block_amount, context.currency)} "
                f"single-transfer cap, and the sender's 24-hour outflow would be "
                f"{projected}, under the "
                f"{format_amount(context.daily_limit, context.currency)} daily limit. "
                f"Risk score: {decision.score}/100."
            )

        if RECIPIENT_BLOCKED in decision.factors:
            return (
                "This transfer is blocked because the recipient is on the "
                "compliance block list. No funds were moved."
            )

        if SINGLE_TRANSFER_LIMIT in decision.factors:
            return (
                f"This {amount} transfer is blocked because it is at or above the "
                f"{format_amount(context.block_amount, context.currency)} "
                "single-transfer limit. No funds were moved."
            )

        if DAILY_LIMIT in decision.factors:
            projected = format_amount(
                context.sent_last_24h + context.amount, context.currency
            )
            return (
                f"This transfer would bring the sender's 24-hour outflow to "
                f"{projected}, above the "
                f"{format_amount(context.daily_limit, context.currency)} limit. "
                "No funds were moved."
            )

        return f"This transfer was blocked: {decision.reason} No funds were moved."


class LLMExplainer:
    """OpenAI-compatible chat completions adapter.

    Works with Z.ai, OpenAI, Groq, OpenRouter, or any compatible endpoint by
    changing ``LLM_BASE_URL`` and ``LLM_MODEL``. No vendor SDK is required.
    """

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float = 5.0,
        post=None,
    ) -> None:
        if not api_key or not base_url or not model:
            raise ValueError("LLM api_key, base_url and model are required.")
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._post = post or httpx.post

    def explain(self, context: ExplanationContext) -> str:
        facts = {
            "decision": "allowed" if context.decision.allowed else "blocked",
            "score": context.decision.score,
            "rule_reason": context.decision.reason,
            "factors": list(context.decision.factors),
            "amount": str(context.amount),
            "currency": context.currency,
            "spent_last_24h": str(context.sent_last_24h),
            "single_transfer_limit": str(context.block_amount),
            "daily_limit": str(context.daily_limit),
        }

        try:
            response = self._post(
                f"{self._base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "temperature": 0.2,
                    "max_tokens": 200,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": json.dumps(facts)},
                    ],
                },
                timeout=self._timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as exc:
            raise ExplanationUnavailable("LLM request failed.") from exc
        except ValueError as exc:
            raise ExplanationUnavailable("LLM response was not valid JSON.") from exc

        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ExplanationUnavailable("Unexpected LLM response shape.") from exc

        if not isinstance(content, str) or not content.strip():
            raise ExplanationUnavailable("LLM returned an empty explanation.")

        return " ".join(content.split())[:MAX_EXPLANATION_CHARS]


def build_llm_explainer() -> LLMExplainer | None:
    """Return a configured adapter, or ``None`` when AI is off/incomplete."""
    if not settings.AI_EXPLANATIONS_ENABLED:
        return None

    missing = [
        name
        for name, value in (
            ("LLM_API_KEY", settings.LLM_API_KEY),
            ("LLM_BASE_URL", settings.LLM_BASE_URL),
            ("LLM_MODEL", settings.LLM_MODEL),
        )
        if not value
    ]
    if missing:
        logger.warning(
            "AI explanations enabled but LLM config is incomplete (%s); "
            "using deterministic fallback.",
            ", ".join(missing),
        )
        return None

    return LLMExplainer(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )


_UNSET = object()


class RiskExplanationService:
    """Preview a transfer's risk decision and explain it (never moves money)."""

    def __init__(
        self,
        policy: RiskPolicy | None = None,
        provider: ExplanationProvider | None | object = _UNSET,
        deterministic: DeterministicExplainer | None = None,
    ) -> None:
        self._policy = policy or RuleBasedRiskPolicy()
        self._deterministic = deterministic or DeterministicExplainer()
        self._provider = build_llm_explainer() if provider is _UNSET else provider

    def preview(
        self, *, sender, recipient_email: str, amount
    ) -> RiskExplanation:
        amount = quantize_amount(amount)
        if amount <= 0:
            raise InvalidAmountError()

        recipient = User.objects.filter(
            email__iexact=recipient_email.strip()
        ).first()
        if recipient is None or not recipient.is_active:
            raise RecipientNotFoundError()
        if recipient.pk == sender.pk:
            raise SelfTransferError()

        decision = self._policy.assess(
            sender=sender, receiver=recipient, amount=amount
        )

        sender_wallet = getattr(sender, "wallet", None)
        context = ExplanationContext(
            amount=amount,
            currency=sender_wallet.currency if sender_wallet else "USD",
            decision=decision,
            sent_last_24h=outflow_last_24h(sender),
            block_amount=getattr(
                self._policy,
                "block_amount",
                Decimal(str(settings.RISK_BLOCK_AMOUNT)),
            ),
            daily_limit=getattr(
                self._policy,
                "daily_limit",
                Decimal(str(settings.RISK_DAILY_LIMIT)),
            ),
        )

        explanation: str | None = None
        source = "deterministic"

        if self._provider is not None:
            try:
                candidate = self._provider.explain(context)
                if isinstance(candidate, str) and candidate.strip():
                    explanation = candidate.strip()[:MAX_EXPLANATION_CHARS]
                    source = "ai"
            except Exception:
                logger.warning(
                    "LLM risk explanation failed; using deterministic fallback.",
                    exc_info=True,
                )

        if explanation is None:
            explanation = self._deterministic.explain(context)

        return RiskExplanation(
            allowed=decision.allowed,
            score=decision.score,
            reason=decision.reason,
            factors=decision.factors,
            explanation=explanation,
            source=source,
        )
