from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import UUIDModel

SESSION_TITLE_LIMIT = 24
SESSION_TITLE_LENGTH_MESSAGE = f"Use a title of at most {SESSION_TITLE_LIMIT} characters."


class CommunitySession(UUIDModel):
    class MediaMode(models.TextChoices):
        AUDIO = "audio", "Audio Space"
        VIDEO = "video", "Video session"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        LIVE = "live", "Live"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_community_sessions",
        db_index=False,
    )
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)
    # Keep storage for titles saved before the scheduling limit was introduced.
    title = models.CharField(max_length=200)
    description_ciphertext = models.TextField()
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    display_timezone = models.CharField(max_length=64)
    max_members = models.PositiveSmallIntegerField(default=12)
    media_mode = models.CharField(max_length=5, choices=MediaMode.choices, default=MediaMode.AUDIO)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ("starts_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(media_mode__in=["audio", "video"]), name="cs_valid_media_mode"
            ),
            models.UniqueConstraint(
                fields=["creator", "submission_id"], name="cs_creator_submission_unique"
            ),
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")), name="cs_positive_time_window"
            ),
            models.CheckConstraint(
                condition=Q(max_members__gte=1, max_members__lte=100), name="cs_bounded_capacity"
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="cs_positive_version"),
            models.CheckConstraint(
                condition=Q(status__in=["draft", "scheduled", "live", "completed", "cancelled"]),
                name="cs_valid_status",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "starts_at", "id"], name="cs_schedule_cursor"),
            models.Index(fields=["status", "ends_at", "id"], name="cs_expiry_lookup"),
        ]


class SessionHost(UUIDModel):
    class Role(models.TextChoices):
        HOST = "host", "Host"
        COHOST = "cohost", "Co-host"

    session = models.ForeignKey(
        CommunitySession, on_delete=models.PROTECT, related_name="hosts", db_index=False
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_host_roles",
        db_index=False,
    )
    role = models.CharField(max_length=8, choices=Role.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["session", "user"], name="cs_unique_session_host"),
            models.CheckConstraint(
                condition=Q(role__in=["host", "cohost"]), name="cs_valid_host_role"
            ),
            models.UniqueConstraint(
                fields=["session"], condition=Q(role="host"), name="cs_one_primary_host"
            ),
        ]
        indexes = [models.Index(fields=["user", "session"], name="cs_host_overlap_lookup")]


class SessionRegistration(UUIDModel):
    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        CANCELLED = "cancelled", "Cancelled"
        REMOVED = "removed", "Removed by moderator"

    session = models.ForeignKey(
        CommunitySession, on_delete=models.PROTECT, related_name="registrations", db_index=False
    )
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_registrations",
        db_index=False,
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REGISTERED)
    version = models.PositiveIntegerField(default=1)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["session", "member"], name="cs_unique_member_registration"
            ),
            models.CheckConstraint(
                condition=Q(status__in=["registered", "cancelled", "removed"]),
                name="cs_registration_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="cs_registration_positive_version"
            ),
        ]
        indexes = [
            models.Index(fields=["session", "status", "id"], name="cs_registered_capacity"),
            models.Index(fields=["member", "status", "session"], name="cs_member_registrations"),
        ]


class SessionEvent(UUIDModel):
    session = models.ForeignKey(
        CommunitySession, on_delete=models.PROTECT, related_name="events", db_index=False
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True)
    action = models.CharField(max_length=16)
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12, choices=CommunitySession.Status.choices)
    version = models.PositiveIntegerField()
    evidence_ciphertext = models.TextField(blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(fields=["session", "version"], name="cs_event_unique_version")
        ]
        indexes = [
            models.Index(fields=["session", "-created_at", "-id"], name="cs_session_event_cursor")
        ]


class RegistrationEvent(UUIDModel):
    registration = models.ForeignKey(
        SessionRegistration, on_delete=models.PROTECT, related_name="events", db_index=False
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True)
    action = models.CharField(max_length=24)
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12, choices=SessionRegistration.Status.choices)
    version = models.PositiveIntegerField()
    note_ciphertext = models.TextField(blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["registration", "version"], name="cs_registration_event_version"
            )
        ]
        indexes = [
            models.Index(
                fields=["registration", "-created_at", "-id"], name="cs_registration_event_cursor"
            )
        ]


class SessionReminder(UUIDModel):
    session = models.ForeignKey(
        CommunitySession, on_delete=models.PROTECT, related_name="reminders"
    )
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    schedule_version = models.PositiveIntegerField()
    registration_version = models.PositiveIntegerField()
    due_at = models.DateTimeField()
    is_cancelled = models.BooleanField(default=False)
    queued_at = models.DateTimeField(null=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["session", "member", "schedule_version", "registration_version"],
                name="cs_unique_reminder_generation",
            )
        ]
        indexes = [
            models.Index(
                fields=["due_at", "id"],
                condition=Q(is_cancelled=False, queued_at__isnull=True),
                name="cs_due_reminders",
            )
        ]
