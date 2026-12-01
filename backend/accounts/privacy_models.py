"""Operational account-closure requests; clinical retention is a separate process."""

from django.conf import settings
from django.db import models

from core.models import UUIDModel


class AccountClosureRequest(UUIDModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        IN_REVIEW = "in_review", "Under review"
        CLOSED_RETAINED = "closed_retained", "Account closed; records retained"
        DECLINED = "declined", "Request declined"

    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="closure_requests"
    )
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64, editable=False)
    reason_ciphertext = models.TextField(editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    version = models.PositiveIntegerField(default=0)
    result_ciphertext = models.TextField(blank=True, editable=False)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="closure_decisions",
        null=True,
    )
    decided_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["member", "submission_id"], name="accounts_closure_submission_unique"
            ),
            models.UniqueConstraint(
                fields=["member"],
                condition=models.Q(status__in=["submitted", "in_review"]),
                name="accounts_closure_one_open",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["submitted", "in_review", "closed_retained", "declined"]
                ),
                name="accounts_closure_status",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status__in=["submitted", "in_review"],
                        decided_by__isnull=True,
                        decided_at__isnull=True,
                        result_ciphertext="",
                    )
                    | (
                        models.Q(
                            status__in=["closed_retained", "declined"],
                            decided_by__isnull=False,
                            decided_at__isnull=False,
                        )
                        & ~models.Q(result_ciphertext="")
                    )
                ),
                name="accounts_closure_decision_fields",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "-created_at", "-id"]),
            models.Index(fields=["member", "-created_at", "-id"]),
            models.Index(fields=["-created_at", "-id"]),
        ]


class AccountClosureEvent(UUIDModel):
    request = models.ForeignKey(
        AccountClosureRequest, on_delete=models.PROTECT, related_name="events"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=20)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    version = models.PositiveIntegerField()
    evidence_ciphertext = models.TextField(editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["request", "version"], name="accounts_closure_event_version"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    action__in=["submitted", "start_review", "close_retained", "decline"]
                ),
                name="accounts_closure_event_action",
            ),
        ]
        indexes = [models.Index(fields=["request", "-created_at", "-id"])]
