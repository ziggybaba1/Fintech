"""Thin HTTP controllers for wallets, ledger history and transfers."""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.generics import ListAPIView, ListCreateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from transactions.models import Transaction, Transfer
from transactions.serializers import (
    TopUpSerializer,
    TransactionSerializer,
    TransferCreateSerializer,
    TransferSerializer,
    WalletSerializer,
)
from transactions.services import TransferService, WalletService


class WalletView(APIView):
    @extend_schema(responses=WalletSerializer)
    def get(self, request):
        wallet = WalletService().open_wallet(request.user)
        return Response(WalletSerializer(wallet).data)


class WalletTopUpView(APIView):
    @extend_schema(request=TopUpSerializer, responses={200: WalletSerializer})
    def post(self, request):
        serializer = TopUpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wallet = WalletService().top_up(request.user, serializer.validated_data["amount"])
        return Response(WalletSerializer(wallet).data)


class TransactionListView(ListAPIView):
    serializer_class = TransactionSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "status",
                str,
                description="Filter by ledger status (pending, success, failed, ...)",
            )
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        queryset = Transaction.objects.filter(wallet__user=self.request.user).select_related(
            "wallet"
        )
        status_filter = self.request.query_params.get("status")
        if status_filter in dict(Transaction.STATUS_CHOICES):
            queryset = queryset.filter(status=status_filter)
        return queryset


class TransferListCreateView(ListCreateAPIView):
    def get_serializer_class(self):
        if self.request.method == "POST":
            return TransferCreateSerializer
        return TransferSerializer

    def get_queryset(self):
        return Transfer.objects.filter(sender__user=self.request.user).select_related(
            "sender__user", "receiver__user"
        )

    def create(self, request, *args, **kwargs):
        serializer = TransferCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        idempotency_key = request.headers.get("Idempotency-Key") or payload.get("idempotency_key")
        result = TransferService().execute(
            sender=request.user,
            recipient_email=payload["recipient_email"],
            amount=payload["amount"],
            description=payload.get("description", ""),
            idempotency_key=idempotency_key,
        )

        response_status = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
        headers = {} if result.created else {"X-Idempotent-Replay": "true"}
        return Response(
            TransferSerializer(result.transfer).data,
            status=response_status,
            headers=headers,
        )
