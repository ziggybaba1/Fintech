from django.contrib import admin

from transactions.models import Settlement, Transaction, Transfer, Wallet


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "balance", "currency", "is_active")
    search_fields = ("user__email",)
    list_filter = ("currency", "is_active")
    raw_id_fields = ("user",)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "wallet",
        "amount",
        "transaction_type",
        "status",
        "created_at",
    )
    list_filter = ("transaction_type", "status", "currency")
    search_fields = ("reference", "wallet__user__email")
    raw_id_fields = ("wallet",)
    readonly_fields = ("id",)


@admin.register(Transfer)
class TransferAdmin(admin.ModelAdmin):
    list_display = ("reference", "sender", "receiver", "amount", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("reference", "sender__user__email", "receiver__user__email")
    raw_id_fields = ("sender", "receiver", "debit_transaction", "credit_transaction")


@admin.register(Settlement)
class SettlementAdmin(admin.ModelAdmin):
    list_display = ("reference", "partner_name", "total_amount", "status", "settlement_date")
    list_filter = ("status", "settlement_type")
    search_fields = ("reference", "partner_name")
