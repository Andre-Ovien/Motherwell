import secrets
from dataclasses import dataclass
from datetime import timedelta
from hmac import compare_digest

import pyotp
from cryptography.fernet import InvalidToken
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed, ValidationError

from accounts.authentication import token_digest
from accounts.email_verification import issue_code_locked, redact_expired_code_jobs, verify_code
from accounts.models import (
    AuthSession,
    EmailVerificationChallenge,
    MemberSignInChallenge,
    MFAChallenge,
    MFADevice,
    User,
)
from accounts.staff_assurance import is_demo_staff
from core.audit import record_event
from core.crypto import decrypt_json
from core.outbox import enqueue


@dataclass(frozen=True)
class IssuedSession:
    session: AuthSession
    access: str
    refresh: str


def _raw_token(prefix):
    return f"{prefix}{secrets.token_urlsafe(48)}"


def _valid_token(token, prefix):
    return isinstance(token, str) and token.startswith(prefix) and len(token) <= 128


def _eligible(user):
    return user.is_active and user.email_verified_at is not None


def _issue_session_locked(
    user, *, mfa_verified_at=None, channel=AuthSession.Channel.API, local_password_login=False
):
    """Caller holds the user lock, shared by all session/password mutations."""
    if local_password_login and (channel != AuthSession.Channel.BROWSER or not is_demo_staff(user)):
        raise AuthenticationFailed("Invalid credentials.")
    if channel not in AuthSession.Channel.values or (
        channel == "browser"
        and (
            user.role == User.Role.MEMBER or (mfa_verified_at is None and not local_password_login)
        )
    ):
        raise AuthenticationFailed("Invalid credentials.")
    now = timezone.now()
    max_sessions = min(max(int(getattr(settings, "AUTH_MAX_SESSIONS", 5)), 1), 20)
    keep = list(
        AuthSession.objects.filter(user=user, revoked_at__isnull=True, refresh_expires_at__gt=now)
        .order_by("-created_at", "-pk")
        .values_list("pk", flat=True)[: max_sessions - 1]
    )
    AuthSession.objects.filter(user=user, revoked_at__isnull=True).exclude(pk__in=keep).update(
        revoked_at=now
    )
    access, refresh = _raw_token("mwa_"), _raw_token("mwr_")
    refresh_seconds = (
        getattr(settings, "AUTH_REFRESH_TTL_SECONDS", 30 * 24 * 3600)
        if user.role == User.Role.MEMBER
        else getattr(settings, "AUTH_STAFF_REFRESH_TTL_SECONDS", 8 * 3600)
    )
    refresh_expires = now + timedelta(seconds=refresh_seconds)
    session = AuthSession.objects.create(
        user=user,
        channel=channel,
        access_digest=token_digest(access),
        refresh_digest=token_digest(refresh),
        access_expires_at=min(
            refresh_expires
            if channel == "browser"
            else now + timedelta(seconds=getattr(settings, "AUTH_ACCESS_TTL_SECONDS", 900)),
            refresh_expires,
        ),
        refresh_expires_at=refresh_expires,
        mfa_verified_at=mfa_verified_at,
        local_password_login=local_password_login,
    )
    record_event(actor=user, action="auth.session_created", target=session)
    return IssuedSession(session=session, access=access, refresh=refresh)


@transaction.atomic
def begin_login(email, password, *, staff_only=False, local_browser=False):
    user = (
        User.objects.select_for_update().filter(email=User.objects.normalize_email(email)).first()
    )
    if user is None:
        # Match the password-hashing work for an existing account.
        User().set_password(password)
        raise AuthenticationFailed("Invalid credentials.")
    if (
        not user.check_password(password)
        or not _eligible(user)
        or (staff_only and user.role == User.Role.MEMBER)
    ):
        raise AuthenticationFailed("Invalid credentials.")
    if user.role == User.Role.MEMBER:
        return _issue_session_locked(user)
    if local_browser and staff_only and is_demo_staff(user):
        record_event(user, "auth.local_demo_password_login", user)
        return _issue_session_locked(
            user, channel=AuthSession.Channel.BROWSER, local_password_login=True
        )
    now = timezone.now()
    MFAChallenge.objects.filter(user=user, consumed_at__isnull=True).update(consumed_at=now)
    raw_challenge = _raw_token("mwc_")
    ttl = getattr(settings, "AUTH_MFA_CHALLENGE_TTL_SECONDS", 300)
    MFAChallenge.objects.create(
        user=user,
        token_digest=token_digest(raw_challenge),
        expires_at=now + timedelta(seconds=ttl),
    )
    return {"mfa_required": True, "challenge": raw_challenge, "expires_in": ttl}


def rotate_session(raw_refresh):
    if not _valid_token(raw_refresh, "mwr_"):
        raise AuthenticationFailed("Invalid credentials.")
    digest = token_digest(raw_refresh)
    user_id = (
        AuthSession.objects.filter(refresh_digest=digest, channel="api")
        .values_list("user_id", flat=True)
        .first()
    )
    if user_id is None:
        raise AuthenticationFailed("Invalid credentials.")
    with transaction.atomic():
        # Consistent lock ordering with login, MFA and password reset prevents deadlocks.
        user = User.objects.select_for_update().get(pk=user_id)
        session = AuthSession.objects.select_for_update().filter(refresh_digest=digest).first()
        now = timezone.now()
        if (
            session is None
            or session.revoked_at is not None
            or session.refresh_expires_at <= now
            or not _eligible(user)
            or (user.role != User.Role.MEMBER and session.mfa_verified_at is None)
        ):
            raise AuthenticationFailed("Invalid credentials.")
        access, refresh = _raw_token("mwa_"), _raw_token("mwr_")
        session.access_digest = token_digest(access)
        session.refresh_digest = token_digest(refresh)
        session.access_expires_at = min(
            now + timedelta(seconds=getattr(settings, "AUTH_ACCESS_TTL_SECONDS", 900)),
            session.refresh_expires_at,
        )
        session.save(
            update_fields=["access_digest", "refresh_digest", "access_expires_at", "updated_at"]
        )
        record_event(actor=user, action="auth.session_rotated", target=session)
        return IssuedSession(session=session, access=access, refresh=refresh)


def verify_mfa(raw_challenge, code, *, channel=AuthSession.Channel.API):
    if not _valid_token(raw_challenge, "mwc_"):
        return None
    digest = token_digest(raw_challenge)
    user_id = (
        MFAChallenge.objects.filter(token_digest=digest).values_list("user_id", flat=True).first()
    )
    if user_id is None:
        return None
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user_id)
        challenge = MFAChallenge.objects.select_for_update().get(token_digest=digest)
        now = timezone.now()
        if (
            not _eligible(user)
            or user.role == User.Role.MEMBER
            or challenge.consumed_at is not None
            or challenge.expires_at <= now
            or challenge.attempts >= 5
        ):
            return None
        challenge.attempts += 1
        device = MFADevice.objects.select_for_update().filter(user=user).first()
        accepted_step = None
        if device is not None:
            try:
                secret = decrypt_json(device.secret_ciphertext)["secret"]
                totp = pyotp.TOTP(secret)
                current_step = int(now.timestamp()) // totp.interval
                for step in (current_step - 1, current_step, current_step + 1):
                    if step > device.last_used_step and compare_digest(
                        totp.at(step * totp.interval), code
                    ):
                        accepted_step = step
                        break
            except (InvalidToken, KeyError, TypeError, ValueError):
                accepted_step = None
        if accepted_step is None:
            if challenge.attempts >= 5:
                challenge.consumed_at = now
            challenge.save(update_fields=["attempts", "consumed_at", "updated_at"])
            # Return, rather than raise inside atomic, so failed-attempt tracking commits.
            return None
        device.last_used_step = accepted_step
        device.confirmed_at = device.confirmed_at or now
        device.save(update_fields=["last_used_step", "confirmed_at", "updated_at"])
        challenge.consumed_at = now
        challenge.save(update_fields=["attempts", "consumed_at", "updated_at"])
        record_event(actor=user, action="auth.mfa_verified", target=device)
        return _issue_session_locked(user, mfa_verified_at=now, channel=channel)


def register_user(*, email, password, first_name="", last_name=""):
    with transaction.atomic():
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    role=User.Role.MEMBER,
                )
        except IntegrityError:
            # The case-insensitive database constraint is authoritative under concurrency.
            return None
        _enqueue_verification(user)
        record_event(actor=user, action="auth.registered", target=user)
        return user


def _enqueue_verification(user):
    return issue_code_locked(user)


def request_email_verification(email):
    with transaction.atomic():
        user = (
            User.objects.select_for_update()
            .filter(
                email=User.objects.normalize_email(email),
                role=User.Role.MEMBER,
                is_active=True,
                email_verified_at__isnull=True,
            )
            .first()
        )
        if user is not None:
            _enqueue_verification(user)


def verify_email(*, email, code):
    return verify_code(email=email, code=code)


def request_password_reset(email):
    user = User.objects.filter(
        email=User.objects.normalize_email(email),
        is_active=True,
        email_verified_at__isnull=False,
    ).first()
    if user is None or not user.has_usable_password():
        return
    with transaction.atomic():
        token = default_token_generator.make_token(user)
        enqueue(
            topic="accounts.reset_password",
            payload={"user_id": str(user.pk), "token": token},
            dedupe_key=f"reset:{user.pk}:{token_digest(token)}",
        )


def confirm_password_reset(*, user_id, token, password):
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError

    with transaction.atomic():
        user = User.objects.select_for_update().filter(pk=user_id).first()
        pending_staff = bool(
            user is not None
            and user.is_active
            and user.is_staff
            and user.role in {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}
            and user.email_verified_at is None
        )
        if (
            user is None
            or not (_eligible(user) or pending_staff)
            or not default_token_generator.check_token(user, token)
        ):
            raise ValidationError({"detail": "Invalid or expired reset link."})
        try:
            validate_password(password, user=user)
        except DjangoValidationError as exc:
            raise ValidationError({"password": exc.messages}) from exc
        user.set_password(password)
        if pending_staff:
            user.email_verified_at = timezone.now()
        user.save(update_fields=["password", "email_verified_at", "updated_at"])
        now = timezone.now()
        AuthSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=now)
        MFAChallenge.objects.filter(user=user, consumed_at__isnull=True).update(consumed_at=now)
        record_event(actor=user, action="auth.password_reset", target=user)
        if pending_staff:
            record_event(actor=user, action="auth.staff_invitation_accepted", target=user)


def revoke_session(session, *, user):
    if isinstance(session, AuthSession):
        with transaction.atomic():
            User.objects.select_for_update().get(pk=user.pk)
            AuthSession.objects.filter(pk=session.pk, user=user, revoked_at__isnull=True).update(
                revoked_at=timezone.now()
            )
            record_event(actor=user, action="auth.session_revoked", target=session)


def cleanup_expired_auth(batch_size=500):
    """Return deleted auth rows plus redacted payloads; never delete user records."""
    if not 1 <= batch_size <= 10000:
        raise ValueError("Batch size must be 1..10000.")
    cutoff = timezone.now() - timedelta(days=7)
    total = 0
    filters = [
        (EmailVerificationChallenge, Q(expires_at__lt=cutoff)),
        (MemberSignInChallenge, Q(expires_at__lt=cutoff)),
        (MFAChallenge, Q(expires_at__lt=cutoff)),
        (AuthSession, Q(refresh_expires_at__lt=cutoff) | Q(revoked_at__lt=cutoff)),
    ]
    for model, condition in filters:
        with transaction.atomic():
            ids = list(
                model.objects.select_for_update(skip_locked=True)
                .filter(condition)
                .order_by("pk")
                .values_list("pk", flat=True)[:batch_size]
            )
            if ids:
                count, _ = model.objects.filter(pk__in=ids).delete()
                total += count
    total += redact_expired_code_jobs(batch_size)
    return total
