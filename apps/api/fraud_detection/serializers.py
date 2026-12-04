"""Schemas for the risk explanation endpoint."""

from decimal import Decimal

from rest_framework import serializers


class RiskExplainRequestSerializer(serializers.Serializer):
    recipient_email = serializers.EmailField()
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )


class RiskExplainResponseSerializer(serializers.Serializer):
    allowed = serializers.BooleanField()
    score = serializers.IntegerField()
    reason = serializers.CharField()
    factors = serializers.ListField(child=serializers.CharField())
    explanation = serializers.CharField()
    source = serializers.ChoiceField(choices=["ai", "deterministic"])
