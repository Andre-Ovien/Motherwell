import json

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from core.models import UUIDModel
from core.questionnaires import validate_questions

from .daily_mood_models import DailyMood, DailyMoodSubmission  # noqa: F401
from .rules import validate_rules


class CheckInTemplate(UUIDModel):
    version = models.PositiveIntegerField(unique=True)
    title = models.CharField(max_length=200)
    questions = models.JSONField(validators=[validate_questions])
    flag_rules = models.JSONField(default=list, blank=True)
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    is_current = models.BooleanField(default=False, editable=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_current"],
                condition=models.Q(is_current=True),
                name="wellness_one_current_template",
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1), name="wellness_template_positive_version"
            ),
            models.CheckConstraint(
                condition=models.Q(is_current=False) | models.Q(published_at__isnull=False),
                name="wellness_current_published",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(published_at__isnull=True, approved_by__isnull=True)
                    | models.Q(published_at__isnull=False, approved_by__isnull=False)
                ),
                name="wellness_publication_approved",
            ),
        ]

    def clean(self):
        super().clean()
        validate_rules(self.questions, self.flag_rules)
        if (
            len(json.dumps({"questions": self.questions, "flag_rules": self.flag_rules}).encode())
            > 48 * 1024
        ):
            raise ValidationError("Template definitions must not exceed 48 KiB.")

    def save(self, *args, **kwargs):
        self.clean()
        if not self._state.adding:
            old = type(self).objects.filter(pk=self.pk, published_at__isnull=False).first()
            if old and any(
                getattr(old, field) != getattr(self, field)
                for field in (
                    "version",
                    "title",
                    "questions",
                    "flag_rules",
                    "published_at",
                    "approved_by_id",
                )
            ):
                raise ValidationError("Published check-in templates are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.published_at is not None:
            raise ValidationError("Published check-in templates cannot be deleted.")
        return super().delete(*args, **kwargs)


class CheckIn(UUIDModel):
    class ReviewStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        IN_REVIEW = "in_review", "In review"
        REVIEWED = "reviewed", "Reviewed"

    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="wellness_check_ins",
        db_index=False,
    )
    template = models.ForeignKey(CheckInTemplate, on_delete=models.PROTECT)
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)
    answers_ciphertext = models.TextField()
    comment_ciphertext = models.TextField(blank=True)
    support_requested = models.BooleanField(default=False)
    flagged_for_review = models.BooleanField(default=False)
    is_urgent = models.BooleanField(default=False)
    review_status = models.CharField(
        max_length=16, choices=ReviewStatus.choices, default=ReviewStatus.PENDING
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_check_ins",
        db_index=False,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reviewed_check_ins",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["member", "submission_id"], name="wellness_member_submission_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1), name="wellness_checkin_positive_version"
            ),
            models.CheckConstraint(
                condition=models.Q(review_status__in=["pending", "in_review", "reviewed"]),
                name="wellness_review_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        review_status="reviewed",
                        reviewed_at__isnull=False,
                        reviewed_by__isnull=False,
                    )
                    | (
                        models.Q(
                            review_status__in=["pending", "in_review"],
                            reviewed_at__isnull=True,
                            reviewed_by__isnull=True,
                        )
                    )
                ),
                name="wellness_review_completion_consistent",
            ),
            models.CheckConstraint(
                condition=models.Q(is_urgent=False) | models.Q(flagged_for_review=True),
                name="wellness_urgent_is_flagged",
            ),
        ]
        indexes = [
            models.Index(fields=["member", "-created_at", "-id"], name="wellness_member_cursor"),
            models.Index(
                fields=["member", "template", "-created_at", "-id"], name="wellness_metric_history"
            ),
            models.Index(
                fields=["review_status", "-created_at", "-id"], name="wellness_review_queue"
            ),
            models.Index(
                fields=["assigned_to", "review_status", "-created_at", "-id"],
                name="wellness_assignee_queue",
            ),
        ]


class ReviewEvent(UUIDModel):
    check_in = models.ForeignKey(
        CheckIn, on_delete=models.PROTECT, related_name="review_events", db_index=False
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=16)
    from_status = models.CharField(max_length=16, choices=CheckIn.ReviewStatus.choices)
    to_status = models.CharField(max_length=16, choices=CheckIn.ReviewStatus.choices)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="checkin_assignment_events",
    )
    version = models.PositiveIntegerField()
    note_ciphertext = models.TextField(blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["check_in", "version"], name="wellness_review_event_unique"
            ),
            models.CheckConstraint(
                condition=models.Q(action__in=["assign", "start", "complete", "reopen"]),
                name="wellness_review_action_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["check_in", "-created_at", "-id"], name="wellness_history_cursor")
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Review history is append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Review history is append-only.")
