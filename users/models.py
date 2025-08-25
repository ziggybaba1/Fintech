from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class CustomUser(AbstractUser):
    # Additional fields for financial app
    phone_number = models.CharField(
        _("phone number"), max_length=20, unique=True, null=True, blank=True
    )
    date_of_birth = models.DateField(_("date of birth"), null=True, blank=True)

    # NEW FIELDS YOU WANT TO ADD
    occupation = models.CharField(
        _("occupation"), max_length=100, blank=True, null=True
    )
    monthly_income = models.DecimalField(
        _("monthly income"), max_digits=12, decimal_places=2, null=True, blank=True
    )
    risk_level = models.CharField(
        _("risk level"),
        max_length=20,
        default="LOW",
        choices=[("LOW", "Low Risk"), ("MEDIUM", "Medium Risk"), ("HIGH", "High Risk")],
    )
    # Risk assessment fields
    last_risk_assessment = models.DateTimeField(
        _("last risk assessment"), null=True, blank=True
    )

    address = models.TextField(_("address"), blank=True)
    government_id = models.CharField(
        _("government ID"), max_length=50, unique=True, null=True, blank=True
    )
    is_verified = models.BooleanField(_("verified status"), default=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    # Required for financial applications
    terms_accepted = models.BooleanField(_("terms accepted"), default=False)
    marketing_consent = models.BooleanField(_("marketing consent"), default=False)

    # Use email as the unique identifier instead of username
    email = models.EmailField(_("email address"), unique=True)

    # Remove username field since we're using email
    username = None

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")

    def __str__(self):
        return self.email
