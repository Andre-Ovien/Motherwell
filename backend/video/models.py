from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import UUIDModel


class VideoRoom(UUIDModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending provisioning"
        READY = "ready", "Ready"
        CLOSING = "closing", "Revocation pending"
        CLOSED = "closed", "Closed"

    session = models.OneToOneField(
        "community_sessions.CommunitySession", on_delete=models.PROTECT, related_name="video_room"
    )
    room_name = models.CharField(max_length=64, unique=True)
    provider_sid = models.CharField(max_length=128, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    version = models.PositiveIntegerField(default=1)
    lease_id = models.UUIDField(null=True)
    locked_until = models.DateTimeField(null=True)
    last_error_code = models.CharField(max_length=64, blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["pending", "ready", "closing", "closed"]),
                name="video_room_valid_status",
            )
        ]


class VideoAdmission(UUIDModel):
    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting for host"
        ADMIT_PENDING = "admit_pending", "Provider admission pending"
        ADMITTED = "admitted", "Provider admitted"
        REVOKE_PENDING = "revoke_pending", "Provider revocation pending"
        REVOKED = "revoked", "Provider revoked"

    session = models.ForeignKey(
        "community_sessions.CommunitySession",
        on_delete=models.PROTECT,
        related_name="video_admissions",
        db_index=False,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="video_admissions",
        db_index=False,
    )
    room_name = models.CharField(max_length=64)
    identity = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.WAITING)
    is_host = models.BooleanField(default=False)
    # Confirmed provider permission, separate from a pending host decision.
    is_speaker = models.BooleanField(default=False)
    desired_speaker = models.BooleanField(default=False)
    speaker_requested = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    participant_sid = models.CharField(max_length=128, blank=True)
    connected_at = models.DateTimeField(null=True)
    admitted_at = models.DateTimeField(null=True)
    last_event_at = models.DateTimeField(null=True)
    credential_issued_at = models.DateTimeField(null=True)
    credential_expires_at = models.DateTimeField(null=True)
    revocation_reason = models.CharField(max_length=64, blank=True)
    revocation_requested_at = models.DateTimeField(null=True)
    revoked_at = models.DateTimeField(null=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["session", "user"],
                condition=~Q(status="revoked"),
                name="video_one_live_user_session",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=["waiting", "admit_pending", "admitted", "revoke_pending", "revoked"]
                ),
                name="video_admission_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="video_admission_positive_version"
            ),
            models.CheckConstraint(
                condition=~Q(status="revoked") | Q(revoked_at__isnull=False),
                name="video_revoked_timestamp",
            ),
            models.CheckConstraint(
                condition=~Q(status="revoke_pending") | Q(revocation_requested_at__isnull=False),
                name="video_revocation_requested",
            ),
        ]
        indexes = [
            models.Index(
                fields=["session", "status", "-created_at", "-id"],
                name="video_session_status_cursor",
            ),
            models.Index(fields=["user", "status"], name="video_user_status"),
            models.Index(
                fields=["user", "-created_at", "-id"],
                condition=Q(is_host=False),
                name="video_member_participation",
            ),
            models.Index(
                fields=["status", "revocation_requested_at"],
                condition=Q(status="revoke_pending"),
                name="video_pending_revocation",
            ),
        ]


class VideoOperation(UUIDModel):
    class Action(models.TextChoices):
        PROVISION = "provision", "Provision room"
        ENABLE = "enable", "Enable media"
        AUDIO_ENABLE = "audio_enable", "Apply audio permissions"
        REVOKE = "revoke", "Revoke participant"
        DELETE = "delete", "Delete room"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        CANCELLED = "cancelled", "Cancelled"
        FAILED = "failed", "Failed"

    room = models.ForeignKey(
        VideoRoom, on_delete=models.PROTECT, related_name="operations", db_index=False
    )
    admission = models.ForeignKey(
        VideoAdmission,
        on_delete=models.PROTECT,
        null=True,
        related_name="operations",
        db_index=False,
    )
    room_name = models.CharField(max_length=64)
    action = models.CharField(max_length=12, choices=Action.choices)
    target_version = models.PositiveIntegerField()
    dedupe_key = models.CharField(max_length=150, unique=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    available_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    lease_id = models.UUIDField(null=True)
    last_error_code = models.CharField(max_length=64, blank=True)

    class Meta(UUIDModel.Meta):
        indexes = [
            models.Index(
                fields=["available_at", "id"],
                condition=Q(status__in=["pending", "running"]),
                name="video_operation_pending",
            ),
            models.Index(fields=["room", "status", "created_at"], name="video_room_operations"),
            models.Index(fields=["admission", "status"], name="video_admission_operations"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(attempts__lte=10), name="video_attempts_bounded")
        ]


class VideoWebhookEvent(UUIDModel):
    provider_event_id = models.CharField(max_length=128, unique=True)
    body_digest = models.CharField(max_length=64)
    event_type = models.CharField(max_length=64)
    event_at = models.DateTimeField()
    applied = models.BooleanField(default=False)
    reason_code = models.CharField(max_length=64, blank=True)


class CareCall(UUIDModel):
    """A private call belongs to the two people in an accepted conversation."""

    conversation_id = models.UUIDField(db_index=True)
    assignment = models.ForeignKey("accounts.CareAssignment", on_delete=models.PROTECT)
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    request_id = models.UUIDField()
    mode = models.CharField(max_length=5, choices=[("audio", "Audio"), ("video", "Video")])
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    scheduled = models.BooleanField(default=False)
    activity = models.OneToOneField(
        "programs.ProgramActivity", null=True, on_delete=models.SET_NULL
    )
    ended_at = models.DateTimeField(null=True)
    member_seen = models.DateTimeField(null=True)
    provider_seen = models.DateTimeField(null=True)
    cleaned_at = models.DateTimeField(null=True)

    @property
    def room_name(self):
        return f"care_{self.pk.hex}"

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["creator", "request_id"], name="care_call_request_once"
            ),
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")), name="care_call_time_window"
            ),
        ]


class CareCallReuseReceipt(UUIDModel):
    """A successful create request that reused an existing call."""

    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_index=False)
    request_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    call = models.ForeignKey(CareCall, on_delete=models.CASCADE)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["creator", "request_id"], name="care_call_reuse_receipt_once"
            )
        ]
