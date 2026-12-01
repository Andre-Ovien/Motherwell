from django.conf import settings
from django.db import models

from core.models import UUIDModel


class PushDevice(UUIDModel):
    class Platform(models.TextChoices):
        IOS = "ios", "iOS"
        ANDROID = "android", "Android"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_index=False)
    auth_session = models.ForeignKey(
        "accounts.AuthSession", on_delete=models.SET_NULL, null=True, related_name="push_devices"
    )
    installation_id = models.UUIDField(unique=True)
    platform = models.CharField(max_length=10, choices=Platform.choices)
    token_digest = models.CharField(max_length=64, editable=False)
    token_ciphertext = models.TextField(editable=False)
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["token_digest"],
                condition=models.Q(is_active=True),
                name="notification_active_token_unique",
            ),
            models.CheckConstraint(condition=models.Q(version__gte=1), name="push_device_version"),
            models.CheckConstraint(
                condition=models.Q(platform__in=["ios", "android"]), name="push_device_platform"
            ),
            models.CheckConstraint(
                condition=models.Q(is_active=False) | ~models.Q(token_ciphertext=""),
                name="push_active_has_token",
            ),
        ]
        indexes = [models.Index(fields=["user", "is_active", "id"])]


class NotificationPreference(UUIDModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    push_enabled = models.BooleanField(default=False)
    messages = models.BooleanField(default=True)
    program = models.BooleanField(default=True)
    sessions = models.BooleanField(default=True)
    community = models.BooleanField(default=True)
    care = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(version__gte=1), name="push_pref_version")
        ]


class Notification(UUIDModel):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_index=False
    )
    source_key = models.CharField(max_length=200)
    kind = models.CharField(max_length=40)
    target_type = models.CharField(max_length=60)
    target_id = models.UUIDField()
    source_version = models.PositiveIntegerField(default=1)
    expires_at = models.DateTimeField(null=True)
    read_at = models.DateTimeField(null=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "source_key"], name="notification_recipient_source_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(source_version__gte=1), name="notification_source_version"
            ),
        ]
        indexes = [
            models.Index(fields=["recipient", "-created_at", "-id"]),
            models.Index(
                fields=["recipient", "-created_at", "-id"],
                condition=models.Q(read_at__isnull=True),
                name="notification_unread_inbox",
            ),
        ]


class PushDelivery(UUIDModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        ACCEPTED = "accepted", "Provider accepted"
        CANCELLED = "cancelled", "Cancelled"
        FAILED = "failed", "Failed"

    notification = models.ForeignKey(
        Notification, on_delete=models.PROTECT, related_name="deliveries"
    )
    device = models.ForeignKey(PushDevice, on_delete=models.PROTECT)
    device_version = models.PositiveIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    available_at = models.DateTimeField()
    locked_until = models.DateTimeField(null=True)
    lease_id = models.UUIDField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    accepted_at = models.DateTimeField(null=True)
    last_error_code = models.CharField(max_length=60, blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["notification", "device"], name="notification_device_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["pending", "running", "accepted", "cancelled", "failed"]
                ),
                name="push_delivery_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(attempts__lte=10), name="push_attempts_bounded"
            ),
            models.CheckConstraint(
                condition=models.Q(status="accepted", accepted_at__isnull=False)
                | (~models.Q(status="accepted") & models.Q(accepted_at__isnull=True)),
                name="push_accepted_timestamp",
            ),
        ]
        indexes = [
            models.Index(
                fields=["available_at", "id"],
                condition=models.Q(status__in=["pending", "running"]),
                name="push_runnable_queue",
            ),
            models.Index(fields=["status", "created_at"]),
        ]
