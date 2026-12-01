import uuid

from django.conf import settings
from django.db import models


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ("-created_at", "-id")


class AuditEvent(UUIDModel):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=100)
    target_id = models.CharField(max_length=100)
    metadata = models.JSONField(default=dict)

    class Meta(UUIDModel.Meta):
        indexes = [
            models.Index(fields=["target_type", "target_id", "-created_at"]),
            models.Index(fields=["action", "-created_at", "-id"], name="audit_action_cursor"),
        ]


class IdempotencyRecord(UUIDModel):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=False)
    operation = models.CharField(max_length=100)
    key_digest = models.CharField(max_length=64)
    request_digest = models.CharField(max_length=64)
    response_ciphertext = models.TextField(default="")
    response_status = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["actor", "operation", "key_digest"], name="unique_actor_operation_key"
            )
        ]


class OutboxEvent(UUIDModel):
    topic = models.CharField(max_length=100)
    payload_ciphertext = models.TextField()
    payload_digest = models.CharField(max_length=64, default="")
    dedupe_key = models.CharField(max_length=200, null=True, blank=True, unique=True)
    available_at = models.DateTimeField()
    locked_until = models.DateTimeField(null=True)
    lease_id = models.UUIDField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    delivered_at = models.DateTimeField(null=True)
    failed_at = models.DateTimeField(null=True)
    last_error_code = models.CharField(max_length=100, blank=True)

    class Meta(UUIDModel.Meta):
        indexes = [
            models.Index(
                fields=["available_at", "id"],
                condition=models.Q(delivered_at__isnull=True, failed_at__isnull=True),
                name="outbox_pending_available",
            ),
            models.Index(
                fields=["delivered_at", "id"],
                condition=models.Q(delivered_at__isnull=False),
                name="outbox_delivered_cleanup",
            ),
        ]


class OutboxFanout(UUIDModel):
    """Durable recipient checkpoint; one bounded page commits with its notifications."""

    source_key = models.CharField(max_length=200, unique=True)
    event = models.OneToOneField(OutboxEvent, on_delete=models.SET_NULL, null=True)
    recipient_cursor = models.UUIDField(null=True)
    completed_at = models.DateTimeField(null=True)
