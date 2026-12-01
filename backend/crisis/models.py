from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from core.models import UUIDModel


class Concern(UUIDModel):
    class Origin(models.TextChoices):
        MEMBER = "member", "Member report"
        CHECK_IN = "check_in", "Wellness check-in"
        MESSAGE = "message", "Urgent conversation"

    class Priority(models.TextChoices):
        ROUTINE = "routine", "Support request"
        URGENT = "urgent", "Urgent concern"

    class Status(models.TextChoices):
        NEW = "new", "New"
        ASSIGNED = "assigned", "Assigned"
        ESCALATED = "escalated", "Escalated"
        CLOSED = "closed", "Closed"

    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="concerns", db_index=False
    )
    origin = models.CharField(max_length=12, choices=Origin.choices)
    source_checkin = models.OneToOneField(
        "wellness.CheckIn",
        on_delete=models.PROTECT,
        related_name="crisis_concern",
        null=True,
        blank=True,
    )
    source_message = models.OneToOneField(
        "messaging.Message",
        on_delete=models.PROTECT,
        related_name="crisis_concern",
        null=True,
        blank=True,
    )
    source_conversation = models.ForeignKey(
        "messaging.Conversation",
        on_delete=models.PROTECT,
        related_name="concerns",
        null=True,
        blank=True,
    )
    submission_id = models.UUIDField(null=True, blank=True)
    payload_digest = models.CharField(max_length=64)
    report_ciphertext = models.TextField()
    priority = models.CharField(max_length=8, choices=Priority.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_concerns",
        null=True,
        blank=True,
        db_index=False,
    )
    version = models.PositiveIntegerField(default=1)
    escalated_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["member", "submission_id"], name="crisis_member_submission_unique"
            ),
            models.UniqueConstraint(
                fields=["source_conversation"],
                condition=~Q(status="closed"),
                name="crisis_one_open_conversation",
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="crisis_positive_version"),
            models.CheckConstraint(
                condition=Q(status__in=["new", "assigned", "escalated", "closed"]),
                name="crisis_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(priority__in=["routine", "urgent"]), name="crisis_valid_priority"
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        origin="member",
                        submission_id__isnull=False,
                        source_checkin__isnull=True,
                        source_message__isnull=True,
                        source_conversation__isnull=True,
                    )
                    | Q(
                        origin="check_in",
                        submission_id__isnull=True,
                        source_checkin__isnull=False,
                        source_message__isnull=True,
                        source_conversation__isnull=True,
                    )
                    | Q(
                        origin="message",
                        submission_id__isnull=True,
                        source_checkin__isnull=True,
                        source_message__isnull=False,
                        source_conversation__isnull=False,
                    )
                ),
                name="crisis_consistent_origin",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="closed", closed_at__isnull=False)
                    | (~Q(status="closed") & Q(closed_at__isnull=True))
                ),
                name="crisis_closed_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="escalated")
                    | Q(escalated_at__isnull=False, assigned_to__isnull=False)
                ),
                name="crisis_escalation_routed",
            ),
            models.CheckConstraint(
                condition=~Q(status="assigned") | Q(assigned_to__isnull=False),
                name="crisis_assignment_required",
            ),
            models.CheckConstraint(
                condition=Q(escalated_at__isnull=True) | Q(status__in=["escalated", "closed"]),
                name="crisis_escalation_preserved",
            ),
        ]
        indexes = [
            models.Index(fields=["member", "-created_at", "-id"], name="crisis_member_cursor"),
            models.Index(
                fields=["status", "priority", "-created_at", "-id"], name="crisis_queue_cursor"
            ),
            models.Index(
                fields=["assigned_to", "status", "-created_at", "-id"],
                name="crisis_assignee_cursor",
            ),
        ]


class ConcernEvent(UUIDModel):
    class Action(models.TextChoices):
        CREATED = "created", "Created"
        ASSIGN = "assign", "Assigned"
        ESCALATE = "escalate", "Escalated"
        FOLLOW_UP = "follow_up", "Follow-up recorded"
        CLOSE = "close", "Closed"
        REOPEN = "reopen", "Reopened"
        SOURCE_UPDATE = "source_update", "New member message"

    class FollowUpKind(models.TextChoices):
        ATTEMPT = "attempt", "Contact attempt"
        CALLBACK = "callback", "Callback"
        REFERRAL = "referral", "Referral"
        INTERVENTION = "intervention", "Intervention"
        NOTE = "note", "Follow-up note"

    concern = models.ForeignKey(
        Concern, on_delete=models.PROTECT, related_name="events", db_index=False
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=16, choices=Action.choices)
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12, choices=Concern.Status.choices)
    version = models.PositiveIntegerField()
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="concern_assignment_history",
        null=True,
        blank=True,
    )
    follow_up_kind = models.CharField(max_length=16, choices=FollowUpKind.choices, blank=True)
    note_ciphertext = models.TextField(blank=True)
    related_message = models.OneToOneField(
        "messaging.Message",
        on_delete=models.PROTECT,
        related_name="concern_event",
        null=True,
        blank=True,
    )

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["concern", "version"], name="crisis_event_unique_version"
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="crisis_event_positive_version"
            ),
            models.CheckConstraint(
                condition=Q(
                    action__in=[
                        "created",
                        "assign",
                        "escalate",
                        "follow_up",
                        "close",
                        "reopen",
                        "source_update",
                    ]
                ),
                name="crisis_event_valid_action",
            ),
            models.CheckConstraint(
                condition=Q(to_status__in=["new", "assigned", "escalated", "closed"]),
                name="crisis_event_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(from_status__in=["", "new", "assigned", "escalated", "closed"]),
                name="crisis_event_valid_previous",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        action="follow_up",
                        follow_up_kind__in=[
                            "attempt",
                            "callback",
                            "referral",
                            "intervention",
                            "note",
                        ],
                    )
                    | (~Q(action="follow_up") & Q(follow_up_kind=""))
                ),
                name="crisis_event_follow_up_kind",
            ),
        ]
        indexes = [
            models.Index(fields=["concern", "-created_at", "-id"], name="crisis_event_cursor")
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Concern history is append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Concern history is append-only.")
