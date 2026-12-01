import uuid
from datetime import timedelta

from django.db import close_old_connections, transaction
from django.db.models import F, Q
from django.utils import timezone

from accounts.models import User
from core.audit import record_event
from core.crypto import decrypt_json

from .models import NotificationPreference, PushDelivery, PushDevice
from .services import device_policy_lock

MAX_ATTEMPTS = 10
LEASE_SECONDS = 120


class DeliveryCancelled(Exception):
    def __init__(self, code="source_unavailable"):
        self.code = code


def claim_batch(limit=3):
    if not 1 <= limit <= 3:
        raise ValueError("Push delivery batches must contain 1-3 operations.")
    now = timezone.now()
    with transaction.atomic():
        queue = (
            PushDelivery.objects.select_for_update(skip_locked=True)
            .filter(status__in=["pending", "running"])
            .filter(Q(locked_until__isnull=True) | Q(locked_until__lte=now))
        )
        exhausted = list(
            queue.filter(attempts__gte=MAX_ATTEMPTS).order_by("available_at", "id")[:limit]
        )
        for row in exhausted:
            row.status = "failed"
            row.last_error_code = "attempts_exhausted"
            row.lease_id = None
            row.locked_until = None
        PushDelivery.objects.bulk_update(
            exhausted, ["status", "last_error_code", "lease_id", "locked_until"]
        )
        rows = list(
            queue.filter(attempts__lt=MAX_ATTEMPTS, available_at__lte=now).order_by(
                "available_at", "id"
            )[:limit]
        )
        for row in rows:
            row.lease_id = uuid.uuid4()
            row.locked_until = now + timedelta(seconds=LEASE_SECONDS)
            row.status = "running"
            row.attempts += 1
            row.updated_at = now
        PushDelivery.objects.bulk_update(
            rows, ["lease_id", "locked_until", "status", "attempts", "updated_at"]
        )
        return rows


def current_delivery(delivery):
    """Read fresh bindings and policy immediately before external send."""
    row = PushDelivery.objects.select_related(
        "notification", "notification__recipient", "device", "device__auth_session"
    ).get(pk=delivery.pk)
    now = timezone.now()
    device, notification = row.device, row.notification
    session, user = device.auth_session, notification.recipient
    if (
        row.status != "running"
        or row.lease_id != delivery.lease_id
        or row.locked_until is None
        or row.locked_until <= now
    ):
        raise DeliveryCancelled("lease_superseded")
    if (
        not device.is_active
        or device.version != row.device_version
        or device.user_id != notification.recipient_id
        or not device.token_ciphertext
        or not user.is_active
        or user.email_verified_at is None
        or session is None
        or session.user_id != user.pk
        or session.revoked_at is not None
        or session.refresh_expires_at <= now
        or (user.role != User.Role.MEMBER and session.mfa_verified_at is None)
    ):
        raise DeliveryCancelled("device_unavailable")
    preference = NotificationPreference.objects.filter(user_id=user.pk).first()
    if (
        preference is None
        or not preference.push_enabled
        or not getattr(preference, notification.kind, False)
    ):
        raise DeliveryCancelled("push_opted_out")
    if notification.expires_at is not None and notification.expires_at <= now:
        raise DeliveryCancelled("notification_expired")
    from . import routing

    if not routing.source_visible(user, notification):
        raise DeliveryCancelled("source_unavailable")
    return row


def execute(delivery):
    from django.db import connection

    from .providers import fcm

    if connection.in_atomic_block:
        raise RuntimeError("Push provider IO must run outside database transactions.")
    row = current_delivery(delivery)
    token = decrypt_json(row.device.token_ciphertext)["token"]
    return fcm.send(token, str(row.notification_id))


def finish(delivery, *, result=None, error=None):
    from .providers.fcm import PushProviderError

    now = timezone.now()
    with transaction.atomic():
        current = PushDelivery.objects.select_for_update().get(pk=delivery.pk)
        if current.status != "running" or current.lease_id != delivery.lease_id:
            return False
        current.locked_until = None
        current.lease_id = None
        if error is None:
            current.status = "accepted"
            current.accepted_at = now
            current.last_error_code = ""
        elif isinstance(error, DeliveryCancelled):
            current.status = "cancelled"
            current.last_error_code = error.code
        else:
            provider_error = isinstance(error, PushProviderError)
            current.last_error_code = error.code if provider_error else "push_delivery_failed"
            retryable = error.retryable if provider_error else True
            current.status = (
                "failed" if not retryable or current.attempts >= MAX_ATTEMPTS else "pending"
            )
            delay = min(3600, 10 * 2**current.attempts)
            if provider_error and error.retry_after is not None:
                delay = max(delay, min(86400, max(0, int(error.retry_after))))
            current.available_at = now + timedelta(seconds=delay)
            if provider_error and error.invalid_token:
                # A stale rejection must never disable a newly rotated token.
                with device_policy_lock():
                    PushDevice.objects.filter(
                        pk=current.device_id, version=current.device_version, is_active=True
                    ).update(
                        is_active=False,
                        token_ciphertext="",
                        version=F("version") + 1,
                        updated_at=now,
                    )
        current.save(
            update_fields=[
                "status",
                "accepted_at",
                "last_error_code",
                "available_at",
                "locked_until",
                "lease_id",
                "updated_at",
            ]
        )
        return True


def process_batch(limit=3):
    count = 0
    try:
        for operation in claim_batch(limit):
            try:
                result = execute(operation)
            except Exception as error:
                finish(operation, error=error)
            else:
                finish(operation, result=result)
            count += 1
        return count
    finally:
        close_old_connections()


@transaction.atomic
def retry_failed(delivery_id):
    row = PushDelivery.objects.select_for_update().get(pk=delivery_id)
    if row.status != "failed":
        raise ValueError("Only failed operations can be retried.")
    row.status = "pending"
    row.attempts = 0
    row.available_at = timezone.now()
    row.last_error_code = ""
    row.lease_id = None
    row.locked_until = None
    row.save(
        update_fields=[
            "status",
            "attempts",
            "available_at",
            "last_error_code",
            "lease_id",
            "locked_until",
            "updated_at",
        ]
    )
    record_event(None, "notifications.push_retried", row, {"status": "pending"})
    return row
