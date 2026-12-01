import secrets
import uuid
from datetime import timedelta
from hmac import compare_digest

from django.conf import settings
from django.core.mail import send_mail
from django.db import connection, transaction
from django.db.models import Case, F, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from accounts.models import EmailVerificationChallenge, User
from core.audit import record_event
from core.crypto import fingerprint_json
from core.models import OutboxEvent
from core.outbox import enqueue

CODE_TTL = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
CODE_WINDOW = timedelta(hours=1)
MAX_ATTEMPTS = 5
MAX_SENDS = 5


def _eligible(user):
    return user.is_active and user.role == User.Role.MEMBER and user.email_verified_at is None


def _digest(user, generation, code):
    return fingerprint_json(
        [
            "email-verification-code-v1",
            str(user.pk),
            user.email,
            user.password,
            str(generation),
            code,
        ]
    )


def _six_digits(code):
    return isinstance(code, str) and len(code) == 6 and code.isascii() and code.isdigit()


def issue_code_locked(user):
    """Caller holds the user row lock; resend never resets the hourly guess budget."""
    if not _eligible(user):
        return False
    now = timezone.now()
    challenge = EmailVerificationChallenge.objects.select_for_update().filter(user=user).first()
    new_window = challenge is None or challenge.window_started_at + CODE_WINDOW <= now
    if challenge is not None and (
        challenge.last_sent_at + RESEND_COOLDOWN > now
        or (
            not new_window
            and (challenge.attempts >= MAX_ATTEMPTS or challenge.sends_in_window >= MAX_SENDS)
        )
    ):
        return False

    # Avoid accidentally reissuing the immediately previous numeric value. Bound
    # the retries even if the random source is broken or replaced by a test fake.
    for _ in range(3):
        code = f"{secrets.randbelow(1_000_000):06d}"
        if challenge is None or not compare_digest(
            challenge.code_digest, _digest(user, challenge.generation, code)
        ):
            break
    else:
        return False

    if challenge is None:
        challenge = EmailVerificationChallenge(user=user)
    challenge.generation = uuid.uuid4()
    challenge.code_digest = _digest(user, challenge.generation, code)
    challenge.expires_at = now + CODE_TTL
    challenge.consumed_at = None
    challenge.last_sent_at = now
    if new_window:
        challenge.attempts = 0
        challenge.window_started_at = now
        challenge.sends_in_window = 1
    else:
        challenge.sends_in_window += 1
    challenge.save()
    enqueue(
        topic="accounts.verify_email",
        payload={
            "user_id": str(user.pk),
            "verification_id": str(challenge.pk),
            "generation": str(challenge.generation),
            "code": code,
        },
        dedupe_key=f"verify-code:{challenge.pk}:{challenge.generation}",
    )
    return True


def verify_code(*, email, code):
    if not _six_digits(code):
        return False
    with transaction.atomic():
        user = (
            User.objects.select_for_update()
            .filter(email=User.objects.normalize_email(email))
            .first()
        )
        if user is None or not _eligible(user):
            # Keep a keyed comparison on this path too; never return eligibility.
            compare_digest(fingerprint_json(["unknown-verification", email, code]), "0" * 64)
            return False
        challenge = EmailVerificationChallenge.objects.select_for_update().filter(user=user).first()
        now = timezone.now()
        if (
            challenge is None
            or challenge.consumed_at is not None
            or challenge.expires_at <= now
            or challenge.attempts >= MAX_ATTEMPTS
        ):
            return False
        accepted = compare_digest(challenge.code_digest, _digest(user, challenge.generation, code))
        challenge.attempts += 1
        if accepted or challenge.attempts >= MAX_ATTEMPTS:
            challenge.consumed_at = now
        challenge.save(update_fields=["attempts", "consumed_at", "updated_at"])
        if not accepted:
            # Return instead of raising so failed-attempt accounting commits.
            return False
        user.email_verified_at = now
        user.save(update_fields=["email_verified_at", "updated_at"])
        record_event(actor=user, action="auth.email_verified", target=user)
        return True


def deliver_code_email(payload):
    """Suppress obsolete jobs without holding database locks during SMTP work.

    An in-flight email can still race a resend after this read; the old code is
    already invalid server-side. Only the latest live generation can verify.
    """
    if connection.in_atomic_block:
        raise RuntimeError("Verification email must be delivered outside database transactions.")
    if not isinstance(payload, dict) or not _six_digits(payload.get("code")):
        return  # Includes retired link-based verification events.
    try:
        verification_id = uuid.UUID(str(payload.get("verification_id", "")))
        generation = uuid.UUID(str(payload.get("generation", "")))
        user_id = uuid.UUID(str(payload.get("user_id", "")))
    except (TypeError, ValueError, AttributeError):
        return
    challenge = (
        EmailVerificationChallenge.objects.select_related("user")
        .filter(pk=verification_id, user_id=user_id, generation=generation)
        .first()
    )
    if (
        challenge is None
        or not _eligible(challenge.user)
        or challenge.consumed_at is not None
        or challenge.expires_at <= timezone.now()
        or challenge.attempts >= MAX_ATTEMPTS
        or not compare_digest(
            challenge.code_digest,
            _digest(challenge.user, challenge.generation, payload["code"]),
        )
    ):
        return
    if getattr(settings, "DEVELOPMENT_TERMINAL_VERIFICATION_CODES", False):
        from django.core.exceptions import ImproperlyConfigured

        if not getattr(settings, "LOCAL_DEVELOPMENT", False):
            raise ImproperlyConfigured("Terminal verification codes require local development.")
        # Explicit local testing only. Keep the ordinary issued-code lifecycle,
        # expiry and consumption checks above; never return a code through HTTP,
        # log a password/reset link, or enable this in production settings.
        print(f"MotherWell development verification code: {payload['code']}", flush=True)
        return
    send_mail(
        "Your MotherWell verification code",
        f"Your verification code is: {payload['code']}\n"
        "It expires 10 minutes after it was requested. Use the latest code in the MotherWell app.\n"
        "If you did not request this, ignore this email.",
        settings.DEFAULT_FROM_EMAIL,
        [challenge.user.email],
        fail_silently=False,
    )


def redact_expired_code_jobs(batch_size):
    """Erase expired encrypted code payloads while retaining delivery metadata."""
    now = timezone.now()
    with transaction.atomic():
        ids = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(
                topic="accounts.verify_email",
                delivered_at__isnull=True,
                created_at__lt=now - CODE_TTL - timedelta(minutes=1),
            )
            .exclude(payload_ciphertext="")
            .order_by("created_at", "id")
            .values_list("pk", flat=True)[:batch_size]
        )
        return OutboxEvent.objects.filter(pk__in=ids).update(
            payload_ciphertext="",
            failed_at=Coalesce("failed_at", Value(now)),
            last_error_code=Case(
                When(failed_at__isnull=True, then=Value("verification_expired")),
                default=F("last_error_code"),
            ),
            lease_id=None,
            locked_until=None,
            updated_at=now,
        )
