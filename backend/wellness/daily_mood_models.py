"""Personal self-reported moods, separate from approved clinical questionnaires."""

from django.conf import settings
from django.db import models

from core.models import UUIDModel


class DailyMood(UUIDModel):
    class Mood(models.TextChoices):
        HAPPY = "happy", "Happy"
        CALM = "calm", "Calm"
        OKAY = "okay", "Okay"
        WORRIED = "worried", "Worried"
        SAD = "sad", "Sad"
        OVERWHELMED = "overwhelmed", "Overwhelmed"

    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    day = models.DateField()
    offset_minutes = models.SmallIntegerField()
    mood_ciphertext = models.TextField()
    version = models.PositiveIntegerField(default=1)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(fields=["member", "day"], name="wellness_daily_member_day"),
            models.CheckConstraint(
                condition=models.Q(version__gte=1), name="wellness_daily_version"
            ),
            models.CheckConstraint(
                condition=models.Q(offset_minutes__gte=-840, offset_minutes__lte=840),
                name="wellness_daily_offset",
            ),
        ]


class DailyMoodSubmission(UUIDModel):
    """Permanent encrypted receipts keep an old retry from rewriting a newer mood."""

    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)
    record = models.ForeignKey(DailyMood, on_delete=models.PROTECT)
    response_ciphertext = models.TextField()
    response_status = models.PositiveSmallIntegerField()

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["member", "submission_id"], name="wellness_daily_submission"
            ),
            models.CheckConstraint(
                condition=models.Q(response_status__in=[200, 201]),
                name="wellness_daily_receipt_status",
            ),
        ]
