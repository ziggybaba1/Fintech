"""HTTP boundary for risk previews and explanations."""

from dataclasses import asdict

from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from fraud_detection.explanation import RiskExplanationService
from fraud_detection.serializers import (
    RiskExplainRequestSerializer,
    RiskExplainResponseSerializer,
)


class RiskExplainView(APIView):
    """Preview a transfer's risk decision without moving money.

    Responses always include a deterministic explanation. When AI explanations
    are enabled and healthy, ``source`` is ``"ai"``; otherwise it is
    ``"deterministic"``. The decision itself never comes from the LLM.
    """

    @extend_schema(
        request=RiskExplainRequestSerializer,
        responses={200: RiskExplainResponseSerializer},
        tags=["Risk"],
        summary="Explain a hypothetical transfer's risk decision",
    )
    def post(self, request):
        serializer = RiskExplainRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = RiskExplanationService().preview(
            sender=request.user,
            recipient_email=serializer.validated_data["recipient_email"],
            amount=serializer.validated_data["amount"],
        )
        return Response(asdict(result))
