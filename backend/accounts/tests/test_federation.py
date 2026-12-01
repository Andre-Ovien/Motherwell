import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed

from accounts.federation import (
    ProviderUnavailable,
    _key_client,
    begin_member_sign_in,
    verify_member_identity,
)
from accounts.models import MemberExternalIdentity, MemberSignInChallenge, User

ISSUERS = {"apple": "https://appleid.apple.com", "google": "https://accounts.google.com"}


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def configure_providers(settings, signing_key):
    _key_client.cache_clear()
    settings.MEMBER_APPLE_CLIENT_ID = "test.apple.client"
    settings.MEMBER_GOOGLE_CLIENT_ID = "test.google.client"
    public_key = jwt.algorithms.RSAAlgorithm.to_jwk(signing_key.public_key(), as_dict=True)
    with patch.object(
        jwt.PyJWKClient,
        "fetch_data",
        return_value={"keys": [dict(public_key, kid="test-key", alg="RS256", use="sig")]},
    ) as fetch:
        yield fetch
    _key_client.cache_clear()


def issue_token(provider, nonce, key, *, changes=None, omit=()):
    now = int(time.time())
    claims = {
        "iss": ISSUERS[provider],
        "aud": f"test.{provider}.client",
        "sub": "subject-37",
        "iat": now,
        "exp": now + 300,
        "nonce": nonce,
    }
    claims.update(changes or {})
    for field in omit:
        del claims[field]
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-key"})


@pytest.mark.django_db
@pytest.mark.parametrize("provider", ["apple", "google"])
def test_verified_identity_uses_provider_subject_once(provider, signing_key):
    member = User.objects.create_user("member@example.test", email_verified_at=timezone.now())
    MemberExternalIdentity.objects.create(member=member, provider=provider, subject="subject-37")
    challenge = begin_member_sign_in(provider)
    token = issue_token(provider, challenge.nonce, signing_key)
    identity = verify_member_identity(challenge.id, token)
    assert identity.provider == provider
    assert identity.linked_member() == member
    with pytest.raises(AuthenticationFailed):
        verify_member_identity(challenge.id, token)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("changes", "omit"),
    [
        ({"aud": "another.app"}, ()),
        ({"iss": ISSUERS["google"]}, ()),
        ({"exp": 1}, ()),
        ({"nonce": "different"}, ()),
        ({}, ("nonce",)),
        ({"sub": " "}, ()),
        ({"sub": 42}, ()),
        ({}, ("iat",)),
    ],
)
def test_invalid_claims_preserve_challenge(changes, omit, signing_key):
    challenge = begin_member_sign_in("apple")
    invalid = issue_token("apple", challenge.nonce, signing_key, changes=changes, omit=omit)
    with pytest.raises(AuthenticationFailed):
        verify_member_identity(challenge.id, invalid)
    assert MemberSignInChallenge.objects.filter(pk=challenge.id).exists()


@pytest.mark.django_db
def test_invalid_signature_and_expired_challenge(signing_key):
    challenge = begin_member_sign_in("apple")
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(AuthenticationFailed):
        verify_member_identity(challenge.id, issue_token("apple", challenge.nonce, other_key))
    MemberSignInChallenge.objects.filter(pk=challenge.id).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    with pytest.raises(AuthenticationFailed):
        verify_member_identity(challenge.id, issue_token("apple", challenge.nonce, signing_key))


@pytest.mark.django_db
def test_disabled_provider_and_temporary_failure(settings, signing_key, configure_providers):
    settings.MEMBER_APPLE_CLIENT_ID = ""
    for provider in ("apple", "unknown"):
        with pytest.raises(ProviderUnavailable):
            begin_member_sign_in(provider)
    assert not MemberSignInChallenge.objects.exists()
    configure_providers.assert_not_called()
    challenge = begin_member_sign_in("google")
    configure_providers.side_effect = jwt.PyJWKClientConnectionError("offline")
    token = issue_token("google", challenge.nonce, signing_key)
    with pytest.raises(ProviderUnavailable):
        verify_member_identity(challenge.id, token)
    configure_providers.side_effect = None
    assert verify_member_identity(challenge.id, token).subject == "subject-37"


@pytest.mark.django_db
def test_matching_email_and_other_provider_do_not_grant_access(signing_key):
    member = User.objects.create_user("member@example.test", email_verified_at=timezone.now())
    MemberExternalIdentity.objects.create(member=member, provider="apple", subject="subject-37")
    challenge = begin_member_sign_in("google")
    token = issue_token(
        "google",
        challenge.nonce,
        signing_key,
        changes={
            "email": member.email,
            "email_verified": True,
        },
    )
    identity = verify_member_identity(challenge.id, token)
    assert identity.linked_member() is None
    MemberExternalIdentity.objects.create(
        member=member, provider="google", subject=identity.subject
    )
    staff = User.objects.create_superuser("staff@example.test")
    with pytest.raises(IntegrityError), transaction.atomic():
        MemberExternalIdentity.objects.create(
            member=staff, provider="google", subject=identity.subject
        )
    for state in (
        {"is_active": False},
        {"is_active": True, "email_verified_at": None},
        {"email_verified_at": timezone.now(), "role": User.Role.CARE, "is_staff": True},
    ):
        User.objects.filter(pk=member.pk).update(**state)
        assert identity.linked_member() is None


@pytest.mark.django_db(transaction=True)
def test_simultaneous_exchange_consumes_challenge_once(signing_key):
    challenge = begin_member_sign_in("apple")
    token = issue_token("apple", challenge.nonce, signing_key)
    barrier = Barrier(2, timeout=10)
    original_decode = jwt.decode

    def synchronized_decode(*args, **kwargs):
        claims = original_decode(*args, **kwargs)
        barrier.wait()
        return claims

    def exchange():
        close_old_connections()
        try:
            verify_member_identity(challenge.id, token)
            return True
        except AuthenticationFailed:
            return False
        finally:
            connections.close_all()

    with (
        patch("accounts.federation.jwt.decode", side_effect=synchronized_decode),
        ThreadPoolExecutor(2) as executor,
    ):
        results = [executor.submit(exchange) for _ in range(2)]
        assert sorted(result.result() for result in results) == [False, True]
