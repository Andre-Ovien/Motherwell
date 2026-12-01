"""Remember a verified development host's browser on this Mac for one week."""

from datetime import datetime
from hashlib import sha256
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sessions.backends.db import SessionStore
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from accounts.authentication import token_digest
from accounts.models import AuthSession, MFAChallenge, MFADevice, User
from accounts.services import _issue_session_locked
from core.audit import record_event

COOKIE = "motherwell_local_host_browser"
WEEK = 7 * 24 * 60 * 60


def _local_request(request):
    return (
        settings.LOCAL_DEVELOPMENT
        and bool(getattr(settings, "LOCAL_REMEMBERED_STAFF_IDS", ()))
        and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}
        and urlsplit("//" + request.get_host()).hostname in {"localhost", "127.0.0.1", "::1"}
    )


def _eligible(user):
    return (
        str(user.pk) in settings.LOCAL_REMEMBERED_STAFF_IDS
        and user.role == User.Role.CARE
        and user.is_active
        and user.email_verified_at is not None
    )


def remember(request, response, session):
    user = session.user
    if not _local_request(request) or not _eligible(user):
        return
    device = MFADevice.objects.filter(user=user, confirmed_at__isnull=False).first()
    if not device or session.mfa_verified_at is None:
        return
    proof = SessionStore()
    proof["local_host"] = {
        "user": str(user.pk),
        "account_binding": user.get_session_auth_hash(),
        "device": str(device.pk),
        "device_binding": sha256(device.secret_ciphertext.encode()).hexdigest(),
        "verified": session.mfa_verified_at.isoformat(),
    }
    proof.set_expiry(WEEK)
    proof.create()
    response.set_cookie(
        COOKIE,
        proof.session_key,
        max_age=WEEK,
        httponly=True,
        secure=request.is_secure(),
        samesite="Strict",
        path="/staff/login/",
    )


def resume(request, password_challenge):
    key = request.COOKIES.get(COOKIE, "")
    if not key or len(key) != 32 or not key.isalnum() or not _local_request(request):
        return None
    proof = SessionStore(session_key=key).get("local_host")
    if not isinstance(proof, dict):
        return None
    now = timezone.now()
    with transaction.atomic():
        user = User.objects.select_for_update().filter(pk=proof["user"]).first()
        if (
            not user
            or not _eligible(user)
            or not constant_time_compare(proof["account_binding"], user.get_session_auth_hash())
        ):
            return None
        device = MFADevice.objects.filter(
            pk=proof["device"], user=user, confirmed_at__isnull=False
        ).first()
        if not device or not constant_time_compare(
            proof.get("device_binding", ""), sha256(device.secret_ciphertext.encode()).hexdigest()
        ):
            return None
        verified = datetime.fromisoformat(proof["verified"])
        if not 0 <= (now - verified).total_seconds() < WEEK:
            return None
        challenge = (
            MFAChallenge.objects.select_for_update()
            .filter(
                token_digest=token_digest(password_challenge),
                user=user,
                consumed_at__isnull=True,
                expires_at__gt=now,
                attempts__lt=5,
            )
            .first()
        )
        if challenge is None:
            return None
        challenge.consumed_at = now
        challenge.save(update_fields=["consumed_at", "updated_at"])
        record_event(user, "auth.local_verified_browser", user)
        return _issue_session_locked(
            user, mfa_verified_at=verified, channel=AuthSession.Channel.BROWSER
        )
