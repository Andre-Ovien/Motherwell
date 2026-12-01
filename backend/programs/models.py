from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import UUIDModel


class ProgramActivity(UUIDModel):
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    class Meta:
        ordering = ("starts_at", "pk")
        indexes = [models.Index(fields=["member", "starts_at"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")),
                name="program_activity_positive_window",
            ),
        ]


class ContentRecord(UUIDModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        WITHDRAWN = "withdrawn", "Withdrawn"

    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)
    title = models.CharField(max_length=200)
    content_ciphertext = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    version = models.PositiveIntegerField(default=1)
    published_at = models.DateTimeField(null=True)
    withdrawn_at = models.DateTimeField(null=True)

    class Meta(UUIDModel.Meta):
        abstract = True
        constraints = [
            models.UniqueConstraint(
                fields=["creator", "submission_id"], name="%(app_label)s_%(class)s_submission"
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="%(class)s_version_positive"),
            models.CheckConstraint(
                condition=(
                    Q(status="draft", published_at__isnull=True, withdrawn_at__isnull=True)
                    | Q(status="published", published_at__isnull=False, withdrawn_at__isnull=True)
                    | Q(status="withdrawn", published_at__isnull=False, withdrawn_at__isnull=False)
                ),
                name="%(class)s_state_timestamps",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "-created_at", "-id"], name="%(class)s_state_idx")
        ]


class ProgramPublication(ContentRecord):
    revision = models.PositiveIntegerField(unique=True)
    is_current = models.BooleanField(default=False)

    class Meta(ContentRecord.Meta):
        abstract = False
        constraints = [
            *ContentRecord.Meta.constraints,
            models.CheckConstraint(condition=Q(revision__gte=1), name="program_revision_positive"),
            models.CheckConstraint(
                condition=Q(is_current=False) | Q(status="published"),
                name="program_current_published",
            ),
            models.UniqueConstraint(
                fields=["is_current"], condition=Q(is_current=True), name="program_one_current"
            ),
        ]


class Announcement(ContentRecord):
    visible_from = models.DateTimeField()
    expires_at = models.DateTimeField(null=True)

    class Meta(ContentRecord.Meta):
        abstract = False
        constraints = [
            *ContentRecord.Meta.constraints,
            models.CheckConstraint(
                condition=Q(expires_at__isnull=True) | Q(expires_at__gt=models.F("visible_from")),
                name="announcement_positive_window",
            ),
        ]
        indexes = [
            *ContentRecord.Meta.indexes,
            models.Index(
                fields=["-visible_from", "-id"],
                condition=Q(status="published"),
                name="announcement_visible_cursor",
            ),
        ]


class ContentEvent(UUIDModel):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=16)
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12, choices=ContentRecord.Status.choices)
    version = models.PositiveIntegerField()
    evidence_ciphertext = models.TextField()

    class Meta(UUIDModel.Meta):
        abstract = True


class PublicationEvent(ContentEvent):
    publication = models.ForeignKey(ProgramPublication, on_delete=models.PROTECT, db_index=False)

    class Meta(ContentEvent.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(fields=["publication", "version"], name="program_event_version")
        ]
        indexes = [
            models.Index(fields=["publication", "-created_at", "-id"], name="program_event_cursor")
        ]


class AnnouncementEvent(ContentEvent):
    announcement = models.ForeignKey(Announcement, on_delete=models.PROTECT, db_index=False)

    class Meta(ContentEvent.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(
                fields=["announcement", "version"], name="announcement_event_version"
            )
        ]
        indexes = [
            models.Index(
                fields=["announcement", "-created_at", "-id"], name="announcement_event_cursor"
            )
        ]
