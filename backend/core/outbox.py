import hmac
import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from .crypto import decrypt_json, encrypt_json, fingerprint_json
from .models import OutboxEvent

MAX_ATTEMPTS = 10


def enqueue(topic, payload, dedupe_key=None):
    ciphertext = encrypt_json(payload)
    digest = fingerprint_json([topic, payload])
    if len(ciphertext) > 32_768:
        raise ValueError("Outbox payload is too large.")
    try:
        with transaction.atomic():
            return OutboxEvent.objects.create(
                topic=topic,
                payload_ciphertext=ciphertext,
                payload_digest=digest,
                dedupe_key=dedupe_key,
                available_at=timezone.now(),
            )
    except IntegrityError:
        if dedupe_key is None:
            raise
        existing = OutboxEvent.objects.get(dedupe_key=dedupe_key)
        if existing.topic != topic or not hmac.compare_digest(existing.payload_digest, digest):
            raise ValueError("Outbox deduplication key was reused for a different event.") from None
        return existing


def claim_batch(limit=5):
    if not 1 <= limit <= 25:
        raise ValueError("Batch size must be between 1 and 25.")
    now = timezone.now()
    with transaction.atomic():
        exhausted = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(
                delivered_at__isnull=True,
                failed_at__isnull=True,
                attempts__gte=MAX_ATTEMPTS,
            )
            .filter(Q(locked_until__isnull=True) | Q(locked_until__lte=now))
            .order_by("available_at", "id")[:limit]
        )
        for row in exhausted:
            row.failed_at = now
            row.last_error_code = "attempts_exhausted"
            row.lease_id = None
            row.locked_until = None
            row.save(
                update_fields=[
                    "failed_at",
                    "last_error_code",
                    "lease_id",
                    "locked_until",
                    "updated_at",
                ]
            )
        rows = list(
            OutboxEvent.objects.select_for_update(skip_locked=True)
            .filter(
                delivered_at__isnull=True,
                failed_at__isnull=True,
                attempts__lt=MAX_ATTEMPTS,
                available_at__lte=now,
            )
            .filter(Q(locked_until__isnull=True) | Q(locked_until__lte=now))
            .order_by("available_at", "id")[:limit]
        )
        for row in rows:
            row.lease_id = uuid.uuid4()
            row.locked_until = now + timedelta(seconds=120)
            row.attempts += 1
            row.save(update_fields=["lease_id", "locked_until", "attempts", "updated_at"])
        return rows


class DeliveryNotConfigured(Exception):
    pass


class DeliveryDeferred(Exception):
    """A bounded recipient page committed; continue without consuming retry budget."""


class DeliveryLeaseExpired(Exception):
    """The worker can no longer deliver or acknowledge the event."""


def live_claim(event):
    return OutboxEvent.objects.filter(
        pk=event.pk,
        lease_id=event.lease_id,
        locked_until__gt=timezone.now(),
        delivered_at__isnull=True,
        failed_at__isnull=True,
    )


def deliver(event):
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.core.mail import send_mail

    if event.topic not in {"accounts.verify_email", "accounts.reset_password"}:
        from notifications.routing import SUPPORTED_TOPICS, materialize

        if event.topic not in SUPPORTED_TOPICS:
            raise DeliveryNotConfigured()
        if not materialize(event):
            raise DeliveryDeferred()
        return
    if not live_claim(event).exists():
        raise DeliveryLeaseExpired()
    payload = decrypt_json(event.payload_ciphertext)
    if event.topic == "accounts.verify_email":
        from accounts.email_verification import deliver_code_email

        deliver_code_email(payload)
        return
    user = get_user_model().objects.get(pk=payload["user_id"], is_active=True)
    from urllib.parse import urlencode

    purpose = "reset-password"
    query = urlencode({"user_id": str(user.pk), "token": payload["token"]})
    if event.topic == "accounts.reset_password" and user.role != "member":
        from core.public_urls import staff_origin

        origin = staff_origin(
            settings.PUBLIC_STAFF_URL,
            settings.ALLOWED_HOSTS,
            allow_local_http=settings.DEBUG or settings.LOCAL_DEVELOPMENT,
        )
        link = f"{origin}/staff/set-password/?{query}"
    else:
        link = f"{settings.PUBLIC_APP_URL.rstrip('/')}/{purpose}?{query}"
    send_mail(
        "MotherWell account action",
        f"Complete your account action: {link}\nIf you did not request this, ignore this email.",
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )


def finish(event, error=None):
    if isinstance(error, DeliveryLeaseExpired):
        return 0
    now = timezone.now()
    changes = {"locked_until": None, "lease_id": None, "updated_at": now}
    if error is None:
        changes.update(delivered_at=now, last_error_code="", payload_ciphertext="")
    elif isinstance(error, DeliveryDeferred):
        changes.update(
            available_at=now,
            attempts=max(0, event.attempts - 1),
            last_error_code="",
        )
    else:
        code = (
            "delivery_not_configured"
            if isinstance(error, DeliveryNotConfigured)
            else "delivery_failed"
        )
        changes.update(
            last_error_code=code,
            available_at=now + timedelta(seconds=min(3600, 2**event.attempts * 10)),
        )
        if event.attempts >= MAX_ATTEMPTS or isinstance(error, DeliveryNotConfigured):
            changes["failed_at"] = now
    # Fencing prevents an expired worker lease from acknowledging a newer claim.
    return OutboxEvent.objects.filter(
        pk=event.pk, lease_id=event.lease_id, delivered_at__isnull=True
    ).update(**changes)
