"""Internal verification for member sign-in. HTTP and native SDK integration come later."""

import secrets
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from uuid import UUID

import jwt
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed

from accounts.authentication import token_digest
from accounts.models import MemberIdentityProvider, MemberSignInChallenge, User


@dataclass(frozen=True)
class _Provider:
    audience_setting: str
    issuers: tuple[str, ...]
    keys_url: str


_PROVIDERS = {
    MemberIdentityProvider.APPLE: _Provider(
        "MEMBER_APPLE_CLIENT_ID",
        ("https://appleid.apple.com",),
        "https://appleid.apple.com/auth/keys",
    ),
    MemberIdentityProvider.GOOGLE: _Provider(
        "MEMBER_GOOGLE_CLIENT_ID",
        ("https://accounts.google.com", "accounts.google.com"),
        "https://www.googleapis.com/oauth2/v3/certs",
    ),
}


class ProviderUnavailable(Exception):
    """The provider is unconfigured or its signing keys could not be retrieved."""


@dataclass(frozen=True)
class SignInChallenge:
    id: UUID
    nonce: str


@dataclass(frozen=True)
class VerifiedIdentity:
    provider: str
    subject: str

    def linked_member(self):
        return User.objects.filter(
            external_identities__provider=self.provider,
            external_identities__subject=self.subject,
            role=User.Role.MEMBER,
            is_staff=False,
            is_superuser=False,
            is_active=True,
            email_verified_at__isnull=False,
        ).first()


def _configuration(provider):
    config = _PROVIDERS.get(provider)
    if config is None or not (audience := getattr(settings, config.audience_setting).strip()):
        raise ProviderUnavailable("Member sign-in is unavailable for this provider.")
    return config, audience


@lru_cache(maxsize=2)
def _key_client(url):
    return jwt.PyJWKClient(url, timeout=5)


def begin_member_sign_in(provider):
    _configuration(provider)
    nonce = secrets.token_urlsafe(32)
    challenge = MemberSignInChallenge.objects.create(
        provider=provider,
        nonce_digest=token_digest(nonce),
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    return SignInChallenge(challenge.pk, nonce)


def verify_member_identity(challenge_id: UUID, id_token: str) -> VerifiedIdentity:
    """Validate the provider's signed response and consume its challenge exactly once."""
    invalid = "Invalid member sign-in."
    if not isinstance(id_token, str) or len(id_token) > 16_384:
        raise AuthenticationFailed(invalid)
    challenge = MemberSignInChallenge.objects.filter(
        pk=challenge_id, expires_at__gt=timezone.now()
    ).first()
    if challenge is None:
        raise AuthenticationFailed(invalid)
    config, audience = _configuration(challenge.provider)
    try:
        header = jwt.get_unverified_header(id_token)
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not isinstance(kid, str) or not kid:
            raise AuthenticationFailed(invalid)
        key = _key_client(config.keys_url).get_signing_key(kid)
        claims = jwt.decode(
            id_token,
            key,
            algorithms=["RS256"],
            audience=audience,
            issuer=config.issuers,
            options={"require": ["iss", "sub", "aud", "exp", "iat", "nonce"], "strict_aud": True},
        )
    except jwt.PyJWKClientConnectionError as exc:
        raise ProviderUnavailable("Provider signing keys are temporarily unavailable.") from exc
    except (jwt.PyJWTError, TypeError, ValueError, OverflowError) as exc:
        raise AuthenticationFailed(invalid) from exc
    nonce, subject = claims["nonce"], claims["sub"]
    if (
        not isinstance(nonce, str)
        or not nonce.isascii()
        or not secrets.compare_digest(token_digest(nonce), challenge.nonce_digest)
        or not subject.strip()
        or not subject.isascii()
        or not subject.isprintable()
        or len(subject) > 255
    ):
        raise AuthenticationFailed(invalid)
    # Recheck expiry after key retrieval. Only the transaction that deletes the row succeeds.
    consumed, _ = MemberSignInChallenge.objects.filter(
        pk=challenge.pk, expires_at__gt=timezone.now()
    ).delete()
    if not consumed:
        raise AuthenticationFailed(invalid)
    return VerifiedIdentity(challenge.provider, subject)
