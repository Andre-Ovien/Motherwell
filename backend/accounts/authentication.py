import hashlib

from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from accounts.models import AuthSession, User


def token_digest(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class BearerAuthentication(BaseAuthentication):
    """Revocable opaque sessions; authorization always reads current user state."""

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].lower() != b"bearer":
            return None
        if len(header) != 2 or len(header[1]) > 128:
            raise AuthenticationFailed("Invalid credentials.")
        try:
            token = header[1].decode("ascii")
        except UnicodeDecodeError as exc:
            raise AuthenticationFailed("Invalid credentials.") from exc
        if not token.startswith("mwa_"):
            raise AuthenticationFailed("Invalid credentials.")
        now = timezone.now()
        session = (
            AuthSession.objects.select_related("user")
            .filter(
                access_digest=token_digest(token),
                channel=AuthSession.Channel.API,
                revoked_at__isnull=True,
                access_expires_at__gt=now,
                refresh_expires_at__gt=now,
                user__is_active=True,
                user__email_verified_at__isnull=False,
            )
            .first()
        )
        if session is None:
            raise AuthenticationFailed("Invalid credentials.")
        if session.user.role != User.Role.MEMBER and session.mfa_verified_at is None:
            raise AuthenticationFailed("Invalid credentials.")
        return session.user, session

    def authenticate_header(self, request):
        return "Bearer"
