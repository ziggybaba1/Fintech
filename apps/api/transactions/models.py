import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


# Create your models here.
class Wallet(models.Model):
    """Main wallet holding funds for each user"""

    user = models.OneToOneField("users.CustomUser", on_delete=models.CASCADE, related_name="wallet")
    balance = models.DecimalField(
        _("available balance"),
        max_digits=20,  # Enough for 999 trillion with 2 decimals
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(
        _("currency"),
        max_length=3,
        default="USD",
        choices=[
            ("USD", "US Dollar"),
            ("EUR", "Euro"),
            ("GBP", "British Pound"),
            ("NGN", "Nigerian Naira"),
            ("KES", "Kenyan Shilling"),
            ("GHS", "Ghanaian Cedi"),
            # Add more currencies as needed
        ],
    )
    is_active = models.BooleanField(_("is active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("wallet")
        verbose_name_plural = _("wallets")

    def __str__(self):
        return f"{self.user.email} - {self.balance} {self.currency}"

    def can_debit(self, amount):
        """Check if wallet has sufficient balance for debit"""
        return self.balance >= amount

    def _record(
        self,
        *,
        amount: Decimal,
        transaction_type: str,
        balance_before: Decimal,
        reference: str,
        description: str = "",
    ) -> "Transaction":
        """Append a ledger entry. Callers must persist ``self.balance`` first."""
        return Transaction.objects.create(
            wallet=self,
            amount=amount,
            transaction_type=transaction_type,
            status=Transaction.SUCCESS,
            balance_before=balance_before,
            balance_after=self.balance,
            reference=reference,
            description=description,
            currency=self.currency,
            amount_in_usd=amount,
        )

    def credit(self, amount, reference="", description=""):
        """Credit funds to the wallet and append a ledger entry."""
        amount = Decimal(amount)
        if amount <= 0:
            raise ValueError("Credit amount must be greater than zero")

        balance_before = self.balance
        self.balance = balance_before + amount
        self.save(update_fields=["balance", "updated_at"])
        self._record(
            amount=amount,
            transaction_type=Transaction.CREDIT,
            balance_before=balance_before,
            reference=reference or f"CREDIT_{uuid.uuid4().hex[:8]}",
            description=description,
        )
        return self.balance

    def debit(self, amount, reference="", description=""):
        """Debit funds from the wallet with validation and a ledger entry."""
        amount = Decimal(amount)
        if amount <= 0:
            raise ValueError("Debit amount must be greater than zero")
        if not self.can_debit(amount):
            raise ValueError("Insufficient funds")

        balance_before = self.balance
        self.balance = balance_before - amount
        self.save(update_fields=["balance", "updated_at"])
        self._record(
            amount=amount,
            transaction_type=Transaction.DEBIT,
            balance_before=balance_before,
            reference=reference or f"DEBIT_{uuid.uuid4().hex[:8]}",
            description=description,
        )
        return self.balance


class Transaction(models.Model):
    """Core transaction model tracking all money movements"""

    # Transaction Types
    DEBIT = "debit"
    CREDIT = "credit"
    TRANSFER = "transfer"
    SETTLEMENT = "settlement"
    FEE = "fee"
    REVERSAL = "reversal"

    TRANSACTION_TYPE_CHOICES = [
        (DEBIT, _("Debit")),
        (CREDIT, _("Credit")),
        (TRANSFER, _("Transfer")),
        (SETTLEMENT, _("Settlement")),
        (FEE, _("Fee")),
        (REVERSAL, _("Reversal")),
    ]

    # Statuses
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    PROCESSING = "processing"
    REVERSED = "reversed"

    STATUS_CHOICES = [
        (PENDING, _("Pending")),
        (SUCCESS, _("Success")),
        (FAILED, _("Failed")),
        (PROCESSING, _("Processing")),
        (REVERSED, _("Reversed")),
    ]

    # Core Fields
    id = models.UUIDField(_("transaction id"), primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="transactions")
    amount = models.DecimalField(_("amount"), max_digits=20, decimal_places=2)
    transaction_type = models.CharField(_("type"), max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    status = models.CharField(_("status"), max_length=20, choices=STATUS_CHOICES, default=PENDING)

    # Financial Tracking
    balance_before = models.DecimalField(_("balance before"), max_digits=20, decimal_places=2)
    balance_after = models.DecimalField(_("balance after"), max_digits=20, decimal_places=2)

    # References & Metadata
    reference = models.CharField(_("reference"), max_length=100, unique=True)
    external_reference = models.CharField(
        _("external reference"), max_length=100, blank=True, null=True
    )
    description = models.TextField(_("description"), blank=True)

    # FX & Multi-currency
    currency = models.CharField(_("currency"), max_length=3)
    exchange_rate = models.DecimalField(
        _("exchange rate"), max_digits=12, decimal_places=6, default=Decimal("1.0")
    )
    amount_in_usd = models.DecimalField(
        _("amount in USD"),
        max_digits=20,
        decimal_places=2,
        help_text=_("Amount converted to USD for reporting"),
    )

    # Geolocation & Compliance
    ip_address = models.GenericIPAddressField(_("IP address"), blank=True, null=True)
    country_code = models.CharField(_("country code"), max_length=2, blank=True)
    device_fingerprint = models.CharField(_("device fingerprint"), max_length=255, blank=True)

    # Timestamps
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)
    completed_at = models.DateTimeField(_("completed at"), blank=True, null=True)

    class Meta:
        verbose_name = _("transaction")
        verbose_name_plural = _("transactions")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["reference"]),
            models.Index(fields=["wallet", "created_at"]),
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["transaction_type", "created_at"]),
        ]

    def __str__(self):
        return f"{self.reference} - {self.amount} {self.currency}"

    def mark_successful(self):
        """Mark transaction as successful"""
        self.status = self.SUCCESS
        self.completed_at = timezone.now()
        self.save()

    def mark_failed(self, reason=""):
        """Mark transaction as failed"""
        self.status = self.FAILED
        self.description = (
            f"{self.description}. Failed: {reason}" if self.description else f"Failed: {reason}"
        )
        self.completed_at = timezone.now()
        self.save()

    def reverse(self, reversal_reference=""):
        """Reverse a successful transaction and undo its balance effect."""
        if self.status != self.SUCCESS:
            raise ValueError("Only successful transactions can be reversed")

        wallet = self.wallet
        balance_before = wallet.balance
        # Derive direction from the ledger itself: it works for transfers too,
        # where the transaction type alone does not say debit vs credit.
        was_outflow = self.balance_after < self.balance_before
        if was_outflow:
            wallet.balance = balance_before + self.amount
        else:
            if wallet.balance < self.amount:
                raise ValueError("Insufficient funds to reverse this credit")
            wallet.balance = balance_before - self.amount
        wallet.save(update_fields=["balance", "updated_at"])

        reversal = Transaction.objects.create(
            wallet=wallet,
            amount=self.amount,
            transaction_type=self.REVERSAL,
            balance_before=balance_before,
            balance_after=wallet.balance,
            reference=reversal_reference or f"REVERSAL_{self.reference}",
            currency=self.currency,
            exchange_rate=self.exchange_rate,
            amount_in_usd=self.amount_in_usd,
            description=f"Reversal of {self.reference}",
            status=self.SUCCESS,
        )

        self.status = self.REVERSED
        self.save(update_fields=["status", "updated_at"])
        return reversal


class Transfer(models.Model):
    """Handles transfers between wallets (peer-to-peer, internal transfers)"""

    sender = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="sent_transfers")
    receiver = models.ForeignKey(
        Wallet, on_delete=models.CASCADE, related_name="received_transfers"
    )
    amount = models.DecimalField(_("amount"), max_digits=20, decimal_places=2)
    sender_currency = models.CharField(_("sender currency"), max_length=3)
    receiver_currency = models.CharField(_("receiver currency"), max_length=3)
    exchange_rate = models.DecimalField(_("exchange rate"), max_digits=12, decimal_places=6)

    # Fees
    transfer_fee = models.DecimalField(
        _("transfer fee"), max_digits=20, decimal_places=2, default=Decimal("0.00")
    )
    fx_fee = models.DecimalField(
        _("FX fee"), max_digits=20, decimal_places=2, default=Decimal("0.00")
    )

    # References
    reference = models.CharField(_("reference"), max_length=100, unique=True, default=uuid.uuid4)
    debit_transaction = models.OneToOneField(
        Transaction, on_delete=models.CASCADE, related_name="debit_transfer"
    )
    credit_transaction = models.OneToOneField(
        Transaction, on_delete=models.CASCADE, related_name="credit_transfer"
    )

    status = models.CharField(
        _("status"), max_length=20, choices=Transaction.STATUS_CHOICES, default=Transaction.PENDING
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("transfer")
        verbose_name_plural = _("transfers")
        ordering = ["-created_at"]

    def __str__(self):
        return f"Transfer {self.reference} - {self.amount} {self.sender_currency}"


class Settlement(models.Model):
    """Tracks batch settlements with external partners (banks, payment processors)"""

    SETTLEMENT_NET = "net"
    SETTLEMENT_GROSS = "gross"

    SETTLEMENT_TYPE_CHOICES = [
        (SETTLEMENT_NET, _("Net Settlement")),
        (SETTLEMENT_GROSS, _("Gross Settlement")),
    ]

    reference = models.CharField(
        _("settlement reference"), max_length=100, unique=True, default=uuid.uuid4
    )
    settlement_type = models.CharField(_("type"), max_length=20, choices=SETTLEMENT_TYPE_CHOICES)
    total_amount = models.DecimalField(_("total amount"), max_digits=20, decimal_places=2)
    currency = models.CharField(_("currency"), max_length=3)
    settlement_date = models.DateField(_("settlement date"))
    value_date = models.DateField(_("value date"))

    # Partner information
    partner_name = models.CharField(_("partner name"), max_length=100)
    partner_account = models.CharField(_("partner account"), max_length=100)

    # File references
    settlement_file = models.FileField(_("settlement file"), upload_to="settlements/")
    confirmation_file = models.FileField(
        _("confirmation file"), upload_to="settlements/confirmations/", blank=True
    )

    status = models.CharField(
        _("status"), max_length=20, choices=Transaction.STATUS_CHOICES, default=Transaction.PENDING
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("settlement")
        verbose_name_plural = _("settlements")
        ordering = ["-settlement_date"]

    def __str__(self):
        return f"Settlement {self.reference} - {self.total_amount} {self.currency}"
