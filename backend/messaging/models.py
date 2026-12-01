from django.conf import settings
from django.db import models

from core.fields import EncryptedTextField
from core.models import UUIDModel


class Conversation(UUIDModel):
    class Category(models.TextChoices):
        GENERAL = "general", "General Questions"
        MENTAL_HEALTH = "mental_health", "Mental Health Support"
        THERAPIST = "therapist", "Therapist Requests"
        PROGRAM = "program", "Program Assistance"
        URGENT = "urgent", "Urgent Concerns"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"

    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="conversations",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_conversations",
        null=True,
        blank=True,
    )
    category = models.CharField(max_length=20, choices=Category.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    callback_requested = models.BooleanField(default=False)
    flagged = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    last_message_at = models.DateTimeField()

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    category__in=["general", "mental_health", "therapist", "program", "urgent"]
                ),
                name="messaging_valid_category",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["open", "resolved"]),
                name="messaging_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1), name="messaging_positive_version"
            ),
        ]
        indexes = [
            models.Index(fields=["member", "-created_at", "-id"], name="msg_member_created_idx"),
            models.Index(fields=["status", "-created_at", "-id"], name="msg_status_created_idx"),
            models.Index(
                fields=["assigned_to", "status", "-created_at"], name="msg_assignee_status_idx"
            ),
        ]


class Message(UUIDModel):
    MAX_BODY_LENGTH = 8000

    conversation = models.ForeignKey(
        Conversation, on_delete=models.PROTECT, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_messages",
    )
    body = EncryptedTextField(max_length=MAX_BODY_LENGTH)

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=["conversation", "-created_at", "-id"], name="msg_conversation_page_idx"
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(body__regex=r"^mwenc1:gAAAA[A-Za-z0-9_=-]+$"),
                name="messaging_encrypted_body",
            ),
        ]


class MemberFollowUpRequest(UUIDModel):
    """Immutable staff outreach identity, independent of short-lived replay keys."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="follow_up_requests"
    )
    conversation = models.OneToOneField(Conversation, on_delete=models.PROTECT)
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["actor", "submission_id"], name="msg_followup_submission_unique"
            ),
        ]


class MessagingSubmission(UUIDModel):
    """Permanent message identity independent of short-lived response snapshots."""

    class Operation(models.TextChoices):
        CONVERSATION = "conversation", "Start conversation"
        MESSAGE = "message", "Send message"

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation = models.CharField(max_length=16, choices=Operation.choices)
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.PROTECT)
    message = models.OneToOneField(Message, on_delete=models.PROTECT)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["actor", "operation", "submission_id"],
                name="messaging_permanent_submission",
            ),
            models.CheckConstraint(
                condition=models.Q(operation__in=["conversation", "message"]),
                name="messaging_submission_operation",
            ),
        ]


class CareTeamTranscriptEntry(models.Model):
    """An immutable staff-readable copy of a message opened by the handling provider."""

    event_id = models.UUIDField(primary_key=True)
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    conversation_id = models.UUIDField()
    sender_id = models.UUIDField()
    care_provider_id = models.UUIDField(null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    sent_at = models.DateTimeField()
    body = EncryptedTextField(max_length=4000)

    class Meta:
        indexes = [
            models.Index(fields=["member", "-sent_at", "-event_id"], name="care_history_by_member"),
            models.Index(
                fields=["member", "care_provider_id", "-sent_at", "-event_id"],
                name="care_history_by_provider",
                condition=models.Q(care_provider_id__isnull=False),
            ),
        ]
