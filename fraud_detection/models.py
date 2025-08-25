from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings
import uuid


class FraudDetectionProfile(models.Model):
    """Continuous risk assessment profile for each user"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fraud_profile"
    )

    # Risk Scoring
    risk_score = models.DecimalField(
        _("risk score"),
        max_digits=5,
        decimal_places=2,
        default=0.00,
        help_text=_("0.00 (Low Risk) to 100.00 (High Risk)"),
    )
    risk_level = models.CharField(
        _("risk level"),
        max_length=20,
        choices=[
            ("LOW", _("Low Risk")),
            ("MEDIUM", _("Medium Risk")),
            ("HIGH", _("High Risk")),
            ("BLOCKED", _("Blocked")),
        ],
        default="LOW",
    )

    # Behavioral Analysis
    typical_transaction_amount = models.DecimalField(
        _("typical transaction amount"),
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    typical_transaction_count = models.IntegerField(
        _("typical daily transactions"), default=0
    )
    typical_login_time = models.TimeField(
        _("typical login time"), null=True, blank=True
    )
    typical_login_location = models.CharField(
        _("typical login location"), max_length=100, blank=True
    )

    # Flags & Limits
    daily_transaction_limit = models.DecimalField(
        _("daily transaction limit"), max_digits=12, decimal_places=2, default=5000.00
    )
    is_manually_reviewed = models.BooleanField(_("manually reviewed"), default=False)
    review_notes = models.TextField(_("review notes"), blank=True)

    # Timestamps
    last_risk_assessment = models.DateTimeField(
        _("last risk assessment"), auto_now=True
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("fraud detection profile")
        verbose_name_plural = _("fraud detection profiles")

    def __str__(self):
        return f"Fraud Profile - {self.user.email} ({self.risk_level})"

    def update_risk_score(self, new_score, reason=""):
        """Safely update risk score and level"""
        from .tasks import log_risk_change  # Import here to avoid circular imports

        old_score = self.risk_score
        self.risk_score = new_score

        # Update risk level based on score
        if new_score >= 80:
            self.risk_level = "BLOCKED"
        elif new_score >= 60:
            self.risk_level = "HIGH"
        elif new_score >= 30:
            self.risk_level = "MEDIUM"
        else:
            self.risk_level = "LOW"

        self.save()

        # Log this change asynchronously
        log_risk_change.delay(
            user_id=self.user.id,
            old_score=float(old_score),
            new_score=float(new_score),
            reason=reason,
        )


class TransactionRiskAssessment(models.Model):
    """Real-time risk assessment for each transaction"""

    # Assessment Results
    LOW_RISK = "low"
    MEDIUM_RISK = "medium"
    HIGH_RISK = "high"
    BLOCKED = "blocked"

    RISK_CHOICES = [
        (LOW_RISK, _("Low Risk")),
        (MEDIUM_RISK, _("Medium Risk")),
        (HIGH_RISK, _("High Risk")),
        (BLOCKED, _("Blocked")),
    ]

    # Core Relationship
    transaction = models.OneToOneField(
        "transactions.Transaction",
        on_delete=models.CASCADE,
        related_name="risk_assessment",
    )

    # Risk Analysis
    risk_score = models.DecimalField(
        _("risk score"), max_digits=5, decimal_places=2, default=0.00
    )
    risk_level = models.CharField(
        _("risk level"), max_length=20, choices=RISK_CHOICES, default=LOW_RISK
    )
    is_flagged = models.BooleanField(_("is flagged"), default=False)

    # Risk Factors (ML Features)
    amount_deviation = models.DecimalField(
        _("amount deviation from typical"),
        max_digits=10,
        decimal_places=2,
        help_text=_("Percentage deviation from user typical amount"),
    )
    velocity_anomaly = models.BooleanField(
        _("velocity anomaly"),
        default=False,
        help_text=_("Unusual transaction frequency"),
    )
    location_anomaly = models.BooleanField(
        _("location anomaly"),
        default=False,
        help_text=_("Transaction from unusual location"),
    )
    device_anomaly = models.BooleanField(
        _("device anomaly"),
        default=False,
        help_text=_("Transaction from unrecognized device"),
    )
    time_anomaly = models.BooleanField(
        _("time anomaly"), default=False, help_text=_("Transaction at unusual time")
    )
    beneficiary_risk = models.BooleanField(
        _("beneficiary risk"),
        default=False,
        help_text=_("Beneficiary has high risk profile"),
    )

    # ML & Analysis Metadata
    model_version = models.CharField(
        _("model version"),
        max_length=50,
        help_text=_("Version of fraud detection model used"),
    )
    feature_vector = models.JSONField(
        _("feature vector"),
        default=dict,
        help_text=_("Raw features used for ML scoring"),
    )
    explanation = models.JSONField(
        _("explanation"),
        default=dict,
        help_text=_("Explainable AI - why this score was given"),
    )

    # Action & Review
    automated_action = models.CharField(
        _("automated action"),
        max_length=20,
        choices=[
            ("ALLOW", _("Allow")),
            ("REVIEW", _("Flag for Review")),
            ("BLOCK", _("Block")),
            ("HOLD", _("Place on Hold")),
        ],
        default="ALLOW",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_transactions",
    )
    review_notes = models.TextField(_("review notes"), blank=True)
    reviewed_at = models.DateTimeField(_("reviewed at"), null=True, blank=True)

    # Timestamps
    assessed_at = models.DateTimeField(_("assessed at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("transaction risk assessment")
        verbose_name_plural = _("transaction risk assessments")
        ordering = ["-assessed_at"]
        indexes = [
            models.Index(fields=["transaction", "risk_level"]),
            models.Index(fields=["assessed_at", "risk_level"]),
            models.Index(fields=["is_flagged", "assessed_at"]),
        ]

    def __str__(self):
        return f"Risk Assessment - {self.transaction.reference} ({self.risk_level})"

    def require_manual_review(self):
        """Flag this transaction for manual review"""
        self.is_flagged = True
        self.automated_action = "REVIEW"
        self.save()


class FraudPattern(models.Model):
    """Known fraud patterns and rules"""

    PATTERN_TYPES = [
        ("AMOUNT", _("Amount Pattern")),
        ("VELOCITY", _("Velocity Pattern")),
        ("GEOGRAPHY", _("Geographic Pattern")),
        ("BENEFICIARY", _("Beneficiary Pattern")),
        ("BEHAVIORAL", _("Behavioral Pattern")),
    ]

    name = models.CharField(_("pattern name"), max_length=100)
    pattern_type = models.CharField(
        _("pattern type"), max_length=20, choices=PATTERN_TYPES
    )
    description = models.TextField(_("description"))

    # Rule Configuration
    rule_conditions = models.JSONField(
        _("rule conditions"),
        default=dict,
        help_text=_("JSON structure defining pattern conditions"),
    )
    risk_score_impact = models.DecimalField(
        _("risk score impact"),
        max_digits=5,
        decimal_places=2,
        help_text=_("Points to add to risk score when pattern matches"),
    )

    # Activation
    is_active = models.BooleanField(_("is active"), default=True)
    priority = models.IntegerField(
        _("priority"), default=1, help_text=_("Execution priority (1-10)")
    )

    # Metadata
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_fraud_patterns",
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("fraud pattern")
        verbose_name_plural = _("fraud patterns")
        ordering = ["priority", "name"]

    def __str__(self):
        return f"{self.get_pattern_type_display()}: {self.name}"


class FraudIncident(models.Model):
    """Confirmed fraud cases for investigation and ML training"""

    INCIDENT_TYPES = [
        ("ACCOUNT_TAKEOVER", _("Account Takeover")),
        ("MONEY_LAUNDERING", _("Money Laundering")),
        ("SYNTHETIC_IDENTITY", _("Synthetic Identity")),
        ("FRIEND_FRAUD", _("Friendly Fraud")),
        ("CHARGEBACK_FRAUD", _("Chargeback Fraud")),
    ]

    # Core Information
    incident_id = models.UUIDField(
        _("incident ID"), primary_key=True, default=uuid.uuid4, editable=False
    )
    title = models.CharField(_("incident title"), max_length=200)
    incident_type = models.CharField(
        _("incident type"), max_length=50, choices=INCIDENT_TYPES
    )
    description = models.TextField(_("detailed description"))

    # Impact Assessment
    financial_impact = models.DecimalField(
        _("financial impact"), max_digits=12, decimal_places=2, default=0.00
    )
    affected_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="fraud_incidents", blank=True
    )
    affected_transactions = models.ManyToManyField(
        "transactions.Transaction", related_name="fraud_incidents", blank=True
    )

    # Investigation
    status = models.CharField(
        _("investigation status"),
        max_length=20,
        choices=[
            ("OPEN", _("Open")),
            ("INVESTIGATING", _("Under Investigation")),
            ("RESOLVED", _("Resolved")),
            ("ESCALATED", _("Escalated to Authorities")),
        ],
        default="OPEN",
    )
    investigator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="investigated_incidents",
    )
    investigation_notes = models.TextField(_("investigation notes"), blank=True)

    # Prevention Analysis
    root_cause = models.TextField(_("root cause analysis"), blank=True)
    prevention_measures = models.TextField(
        _("prevention measures"),
        blank=True,
        help_text=_("Steps taken to prevent recurrence"),
    )

    # Timelines
    detected_at = models.DateTimeField(_("detected at"))
    resolved_at = models.DateTimeField(_("resolved at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("fraud incident")
        verbose_name_plural = _("fraud incidents")
        ordering = ["-detected_at"]

    def __str__(self):
        return f"Fraud Incident: {self.title} ({self.get_status_display()})"
