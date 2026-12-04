"""Custom authentication backend: authenticate with email instead of username."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailBackend(ModelBackend):
    """Allow ``authenticate(request, email=..., password=...)``.

    ``CustomUser.USERNAME_FIELD`` is already ``email``, but Django's default
    ``ModelBackend`` only reads the ``username`` kwarg. Without this backend,
    ``authenticate(email=...)`` silently returns ``None``.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        email = kwargs.get("email") or username
        if not email or password is None:
            return None

        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(email__iexact=email)
        except UserModel.DoesNotExist:
            # Run the hasher anyway to keep response timing uniform and avoid
            # leaking which emails are registered (user enumeration).
            UserModel().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
