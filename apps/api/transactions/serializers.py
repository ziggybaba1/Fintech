"""Request/response schemas for wallets, ledger entries and transfers."""

from decimal import Decimal

from rest_framework import serializers

from transactions.models import Transaction, Transfer, Wallet


class WalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ("id", "balance", "currency", "is_active", "updated_at")
        read_only_fields = fields


class TopUpSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )


class TransactionSerializer(serializers.ModelSerializer):
    direction = serializers.CharField(source="get_transaction_type_display", read_only=True)

    class Meta:
        model = Transaction
        fields = (
            "id",
            "reference",
            "amount",
            "currency",
            "transaction_type",
            "direction",
            "status",
            "balance_before",
            "balance_after",
            "description",
            "created_at",
        )
        read_only_fields = fields


class TransferCreateSerializer(serializers.Serializer):
    recipient_email = serializers.EmailField()
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )
    description = serializers.CharField(
        required=False, allow_blank=True, max_length=255
    )
    idempotency_key = serializers.CharField(
        required=False, allow_blank=True, max_length=64
    )


class TransferSerializer(serializers.ModelSerializer):
    sender_email = serializers.EmailField(source="sender.user.email", read_only=True)
    receiver_email = serializers.EmailField(source="receiver.user.email", read_only=True)

    class Meta:
        model = Transfer
        fields = (
            "id",
            "reference",
            "sender_email",
            "receiver_email",
            "amount",
            "sender_currency",
            "receiver_currency",
            "status",
            "created_at",
        )
        read_only_fields = fields
