"""Fast, hermetic settings for pytest and CI.

Tests run against in-memory SQLite with an MD5 password hasher so the suite is
seconds rather than minutes. Integration tests against PostgreSQL are left to
the Docker Compose environment.
"""

from config.settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
SANDBOX_TOPUP_ENABLED = True
DEBUG = False

# Tests must never call an external model. AI-path tests inject a fake provider
# or patch the factory explicitly.
AI_EXPLANATIONS_ENABLED = False
