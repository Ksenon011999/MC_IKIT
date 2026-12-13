import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed


class APIKeyAuthentication(BaseAuthentication):
    """Authenticate a request by a static API key bound to one Django user.

    The key and the username are read from environment-backed settings. This
    keeps the existing database schema untouched while still giving the API a
    real user identity for permission checks.
    """

    keyword = "X-API-Key"

    def authenticate(self, request):
        key = request.headers.get(self.keyword)
        if not key:
            return None

        expected_key = getattr(settings, "API_KEY", "")
        if not expected_key or not secrets.compare_digest(key, expected_key):
            raise AuthenticationFailed("Invalid API key.")

        username = getattr(settings, "API_KEY_USERNAME", "")
        if not username:
            raise AuthenticationFailed("API key user is not configured.")

        user_model = get_user_model()
        try:
            user = user_model.objects.get(username=username, is_active=True)
        except user_model.DoesNotExist as exc:
            raise AuthenticationFailed("API key user was not found.") from exc

        return user, key

    def authenticate_header(self, request):
        # A non-empty value makes DRF return 401 instead of 403 when the key is missing.
        return self.keyword
