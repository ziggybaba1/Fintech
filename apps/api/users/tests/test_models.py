"""Regression tests for the email-based user manager (bug: create_user)."""

import pytest

from users.models import CustomUser

pytestmark = pytest.mark.django_db


def test_create_user_hashes_password_and_normalises_domain():
    user = CustomUser.objects.create_user(
        email="Person@EXAMPLE.COM", password="S3curePass!23"
    )

    assert user.pk is not None
    assert user.email == "Person@example.com"
    assert user.is_active is True
    assert user.is_staff is False
    assert user.check_password("S3curePass!23")


def test_create_user_requires_email():
    with pytest.raises(ValueError, match="email"):
        CustomUser.objects.create_user(email="", password="S3curePass!23")


def test_create_superuser_sets_flags():
    admin = CustomUser.objects.create_superuser(
        email="admin@example.com", password="S3curePass!23"
    )

    assert admin.is_staff is True
    assert admin.is_superuser is True
