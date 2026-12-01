from celery import shared_task
from django.db import close_old_connections
from django.utils import timezone

from .models import IdempotencyRecord, OutboxEvent
from .outbox import claim_batch, deliver, finish


@shared_task
def dispatch_outbox():
    try:
        for event in claim_batch(limit=5):
            try:
                deliver(event)
            except Exception as exc:
                finish(event, error=exc)
            else:
                finish(event)
    finally:
        close_old_connections()


@shared_task
def cleanup_expired_records():
    """Bound memory, locks and transaction duration; never prune clinical/audit data."""
    from datetime import timedelta

    now = timezone.now()
    from django.contrib.sessions.models import Session

    session_keys = list(
        Session.objects.filter(expire_date__lt=now)
        .order_by("expire_date", "session_key")
        .values_list("session_key", flat=True)[:500]
    )
    Session.objects.filter(session_key__in=session_keys).delete()
    ids = list(
        IdempotencyRecord.objects.filter(expires_at__lt=now)
        .order_by("expires_at")
        .values_list("pk", flat=True)[:500]
    )
    IdempotencyRecord.objects.filter(pk__in=ids).delete()
    ids = list(
        OutboxEvent.objects.filter(delivered_at__lt=now - timedelta(days=7))
        .order_by("delivered_at", "id")
        .values_list("pk", flat=True)[:500]
    )
    OutboxEvent.objects.filter(pk__in=ids).delete()
    # Authentication has its own bounded cleanup for expired sessions/challenges.
    from accounts import services

    cleanup = getattr(services, "cleanup_expired_auth", None)
    if cleanup:
        cleanup()
