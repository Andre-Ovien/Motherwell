import hmac

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from accounts.models import CareAssignment, User
from core.access import lock_user_eligibility, visible_member_ids
from core.audit import record_event
from core.crypto import fingerprint_json
from core.outbox import enqueue
from messaging.models import Conversation, MemberFollowUpRequest, Message, MessagingSubmission


class ConversationConflict(APIException):
    status_code = 409
    default_detail = "The conversation changed. Reload it before retrying."
    default_code = "conversation_conflict"


class EncryptedMessagingRequired(APIException):
    status_code = 409
    default_detail = "New care messages require the end-to-end encrypted Messages client."
    default_code = "encrypted_messaging_required"


def require_legacy_message_writes():
    if not getattr(settings, "MESSAGING_ALLOW_SERVER_READABLE_LEGACY", False):
        raise EncryptedMessagingRequired()


STAFF_ROLES = (User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN)


def visible_conversations(actor):
    return Conversation.objects.filter(member_id__in=visible_member_ids(actor))


def _lock_live_actor(actor):
    actor = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    if not actor.is_active:
        raise PermissionDenied("This account cannot perform this action.")
    return actor


def _lock_staff_assignments(actor, member_id, assigned_to=None):
    if actor.role not in STAFF_ROLES:
        raise PermissionDenied("Care team access is required.")
    # Lock the authorization row as well as the conversation. Revocation cannot
    # commit halfway through an authorized write. Visibility alone is not a lock.
    staff_ids = [actor.pk] if assigned_to is None else [actor.pk, assigned_to]
    # At most two rows, ordered consistently across conversations to avoid a
    # lock-order inversion when two staff members assign each other concurrently.
    assignments = {
        assignment.staff_id: assignment
        for assignment in CareAssignment.objects.select_for_update(of=("self",))
        .select_related("staff")
        .filter(member_id=member_id, staff_id__in=staff_ids, is_active=True)
        .order_by("staff_id")
    }
    if actor.pk not in assignments:
        raise PermissionDenied("You are not assigned to this member.")
    if assigned_to is not None:
        target = assignments.get(assigned_to)
        if target is None or not target.staff.is_active or target.staff.role not in STAFF_ROLES:
            raise ValidationError(
                {"assigned_to": "Select an active staff member assigned to this member."}
            )


def _locked_conversation(actor, conversation_id, assigned_to=None):
    conversation = get_object_or_404(
        visible_conversations(actor).select_for_update(of=("self",)),
        pk=conversation_id,
    )
    if actor.role == User.Role.MEMBER:
        if conversation.member_id != actor.pk:
            raise PermissionDenied("This conversation is unavailable.")
    else:
        _lock_staff_assignments(actor, conversation.member_id, assigned_to=assigned_to)
    return conversation


def _notify_message(message):
    enqueue(
        "messaging.message_created",
        {"message_id": str(message.pk), "conversation_id": str(message.conversation_id)},
        dedupe_key=f"message:{message.pk}",
    )
    if (
        message.sender.role == User.Role.MEMBER
        and message.conversation.category == Conversation.Category.URGENT
    ):
        from crisis.services import ensure_message_concern

        ensure_message_concern(message)


def _submission(actor, operation, submission_id, digest):
    if submission_id is None:
        return None
    existing = MessagingSubmission.objects.filter(
        actor=actor, operation=operation, submission_id=submission_id
    ).first()
    if existing is not None and not hmac.compare_digest(existing.payload_digest, digest):
        raise ConversationConflict("This submission ID was used for a different request.")
    return existing


def _record_submission(actor, operation, submission_id, digest, conversation, message):
    if submission_id is not None:
        MessagingSubmission.objects.create(
            actor=actor,
            operation=operation,
            submission_id=submission_id,
            payload_digest=digest,
            conversation=conversation,
            message=message,
        )


@transaction.atomic
def create_conversation(*, actor, category, body, callback_requested=False, submission_id=None):
    require_legacy_message_writes()
    actor = _lock_live_actor(actor)
    if actor.role != User.Role.MEMBER:
        raise PermissionDenied("Only members can start conversations.")
    digest = fingerprint_json(
        {"category": category, "body": body, "callback_requested": callback_requested}
    )
    existing = _submission(actor, "conversation", submission_id, digest)
    if existing is not None:
        return get_object_or_404(visible_conversations(actor), pk=existing.conversation_id)
    conversation = Conversation.objects.create(
        member=actor,
        category=category,
        callback_requested=callback_requested,
        flagged=category == Conversation.Category.URGENT,
        last_message_at=timezone.now(),
    )
    message = Message.objects.create(conversation=conversation, sender=actor, body=body)
    _record_submission(actor, "conversation", submission_id, digest, conversation, message)
    record_event(actor=actor, action="messaging.conversation_created", target=conversation)
    _notify_message(message)
    return conversation


@transaction.atomic
def request_member_follow_up(*, actor, member_id, submission_id, category, body):
    """A deliberate member-facing message, never an internal concern note."""
    require_legacy_message_writes()
    actor = _lock_live_actor(actor)
    if actor.role not in STAFF_ROLES or actor.email_verified_at is None:
        raise PermissionDenied("Verified care team access is required.")
    member = lock_member_follow_up_access(actor, member_id)
    if category not in set(Conversation.Category.values) - {Conversation.Category.URGENT}:
        raise ValidationError({"category": "Choose a non-emergency message category."})
    digest = fingerprint_json({"member_id": str(member.pk), "category": category, "body": body})
    existing = MemberFollowUpRequest.objects.filter(
        actor=actor, submission_id=submission_id
    ).first()
    if existing is not None:
        if not hmac.compare_digest(existing.payload_digest, digest):
            raise ConversationConflict("This submission ID was used for a different request.")
        return Conversation.objects.get(pk=existing.conversation_id), False
    conversation = Conversation.objects.create(
        member=member, assigned_to=actor, category=category, last_message_at=timezone.now()
    )
    message = Message.objects.create(conversation=conversation, sender=actor, body=body)
    outreach = MemberFollowUpRequest.objects.create(
        actor=actor,
        member=member,
        conversation=conversation,
        submission_id=submission_id,
        payload_digest=digest,
    )
    record_event(actor, "messaging.member_follow_up_requested", outreach)
    _notify_message(message)
    return conversation, True


def lock_member_follow_up_access(actor, member_id):
    # Caller already holds the idempotency actor lock. Freeze the relationship
    # for fresh writes and cached browser/API responses alike.
    if actor.role not in STAFF_ROLES or actor.email_verified_at is None:
        raise PermissionDenied("Verified care team access is required.")
    get_object_or_404(visible_member_ids(actor), pk=member_id)
    member = lock_user_eligibility(member_id, error_field="member_id")
    if member.role != User.Role.MEMBER or not member.is_active or member.email_verified_at is None:
        raise ValidationError({"member_id": "Select an active verified member."})
    _lock_staff_assignments(actor, member_id)
    return member


def lock_conversation_access(actor, conversation_id):
    """Current source access held through a mutation or cached-response replay."""
    return _locked_conversation(actor, conversation_id)


@transaction.atomic
def create_message(*, actor, conversation_id, body, submission_id=None):
    require_legacy_message_writes()
    actor = _lock_live_actor(actor)
    conversation = _locked_conversation(actor, conversation_id)
    digest = fingerprint_json({"conversation_id": str(conversation.pk), "body": body})
    existing = _submission(actor, "message", submission_id, digest)
    if existing is not None:
        return get_object_or_404(Message, pk=existing.message_id, conversation=conversation)
    if conversation.status != Conversation.Status.OPEN:
        raise ConversationConflict(
            "This conversation is resolved. Care staff must reopen it before replies."
        )
    message = Message.objects.create(conversation=conversation, sender=actor, body=body)
    _record_submission(actor, "message", submission_id, digest, conversation, message)
    conversation.last_message_at = message.created_at
    conversation.version += 1
    conversation.save(update_fields=["last_message_at", "version", "updated_at"])
    record_event(actor=actor, action="messaging.message_created", target=message)
    _notify_message(message)
    return message


@transaction.atomic
def transition_conversation(
    *, actor, conversation_id, version, action, assigned_to=None, flagged=None
):
    actor = _lock_live_actor(actor)
    if actor.role not in STAFF_ROLES:
        raise PermissionDenied("Care team access is required.")
    conversation = _locked_conversation(
        actor, conversation_id, assigned_to=assigned_to if action == "assign" else None
    )
    if conversation.version != version:
        raise ConversationConflict()

    changed_fields = ["version", "updated_at"]
    if action == "assign":
        conversation.assigned_to_id = assigned_to
        changed_fields.append("assigned_to")
    elif action == "resolve":
        if conversation.status != Conversation.Status.OPEN:
            raise ConversationConflict("The conversation is already resolved.")
        conversation.status = Conversation.Status.RESOLVED
        changed_fields.append("status")
    elif action == "reopen":
        if conversation.status != Conversation.Status.RESOLVED:
            raise ConversationConflict("The conversation is already open.")
        conversation.status = Conversation.Status.OPEN
        changed_fields.append("status")
    elif action == "flag":
        if flagged is None:
            raise ValidationError({"flagged": "A flag value is required."})
        conversation.flagged = flagged
        changed_fields.append("flagged")
    else:
        raise ValidationError({"action": "Unsupported action."})

    conversation.version += 1
    conversation.save(update_fields=changed_fields)
    record_event(
        actor=actor,
        action=f"messaging.conversation_{action}",
        target=conversation,
        metadata={"version": conversation.version},
    )
    return conversation
