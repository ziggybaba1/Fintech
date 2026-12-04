from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class CustomUserManager(UserManager):
    """Email-first manager.

    Django's default ``UserManager.create_user(username, ...)`` requires a
    ``username`` argument, which this model does not have. Every call to
    ``create_user(email=..., password=...)`` would otherwise raise ``TypeError``.
    """

    use_in_migrations = False

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The email address must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    # Additional fields for financial app
    phone_number = models.CharField(
        _("phone number"), max_length=20, unique=True, null=True, blank=True
    )
    date_of_birth = models.DateField(_("date of birth"), null=True, blank=True)

    # NEW FIELDS YOU WANT TO ADD
    occupation = models.CharField(_("occupation"), max_length=100, blank=True, null=True)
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
    last_risk_assessment = models.DateTimeField(_("last risk assessment"), null=True, blank=True)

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

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")

    def __str__(self):
        return self.email
