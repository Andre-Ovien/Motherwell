import hmac

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import CareAssignment, User
from core.access import lock_staff_recipient, visible_member_ids
from core.audit import record_event
from core.crypto import encrypt_json, fingerprint_json
from core.outbox import enqueue
from messaging.models import Conversation

from .exceptions import ConcernConflict
from .models import Concern, ConcernEvent

STAFF_ROLES = {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}


def visible_concerns(actor):
    return Concern.objects.filter(member_id__in=visible_member_ids(actor))


def _lock_actor(actor, *, member=False):
    current = get_object_or_404(User.objects.select_for_update(no_key=True), pk=actor.pk)
    roles = {User.Role.MEMBER} if member else STAFF_ROLES
    if not current.is_active or current.role not in roles:
        raise PermissionDenied("This account cannot perform this action.")
    return current


def _lock_assignments(actor, member_id, recipient_id=None):
    ids = [actor.pk] if recipient_id is None else [actor.pk, recipient_id]
    rows = list(
        CareAssignment.objects.select_for_update(of=("self",))
        .filter(
            member_id=member_id,
            staff_id__in=ids,
            is_active=True,
        )
        .order_by("staff_id")
    )
    found = {row.staff_id for row in rows}
    if actor.pk not in found:
        raise PermissionDenied("You are not assigned to this member.")
    if recipient_id is not None and recipient_id not in found:
        raise ValidationError({"assigned_to": "Select staff currently assigned to this member."})


def _event(
    concern,
    actor,
    action,
    previous="",
    *,
    note="",
    resolution_code="",
    follow_up_kind="",
    related_message=None,
):
    payload = {"note": note, "resolution_code": resolution_code}
    return ConcernEvent.objects.create(
        concern=concern,
        actor=actor,
        action=action,
        from_status=previous,
        to_status=concern.status,
        version=concern.version,
        assigned_to_id=concern.assigned_to_id,
        follow_up_kind=follow_up_kind,
        note_ciphertext=encrypt_json(payload) if note or resolution_code else "",
        related_message=related_message,
    )


def _notify(concern, topic):
    enqueue(
        topic,
        {"concern_id": str(concern.pk), "version": concern.version},
        dedupe_key=f"crisis:{concern.pk}:{concern.version}",
    )


def _created(concern, actor, *, message=None):
    _event(concern, actor, ConcernEvent.Action.CREATED, related_message=message)
    record_event(
        actor,
        "crisis.concern.created",
        concern,
        {"status": concern.status, "version": concern.version},
    )
    _notify(concern, "crisis.concern_created")
    return concern


@transaction.atomic
def create_member_concern(*, actor, submission_id, concern_types, details=""):
    actor = _lock_actor(actor, member=True)
    payload = {"concern_types": sorted(concern_types), "details": details}
    digest = fingerprint_json(payload)
    existing = Concern.objects.filter(member=actor, submission_id=submission_id).first()
    if existing is not None:
        if not hmac.compare_digest(existing.payload_digest, digest):
            raise ConcernConflict("The submission ID was already used for different content.")
        return existing, False
    concern = Concern.objects.create(
        member=actor,
        origin=Concern.Origin.MEMBER,
        submission_id=submission_id,
        payload_digest=digest,
        report_ciphertext=encrypt_json(payload),
        priority=Concern.Priority.URGENT,
    )
    return _created(concern, actor), True


@transaction.atomic
def ensure_checkin_concern(checkin):
    if not (checkin.support_requested or checkin.is_urgent):
        return None
    actor = _lock_actor(checkin.member, member=True)
    from wellness.models import CheckIn

    source = (
        CheckIn.objects.select_for_update(of=("self",))
        .only(
            "id",
            "member_id",
            "support_requested",
            "is_urgent",
        )
        .get(pk=checkin.pk)
    )
    if source.member_id != actor.pk:
        raise PermissionDenied()
    existing = Concern.objects.filter(source_checkin=source).first()
    if existing is not None:
        return existing
    payload = {"source_checkin_id": str(source.pk)}
    concern = Concern.objects.create(
        member=actor,
        origin=Concern.Origin.CHECK_IN,
        source_checkin=source,
        payload_digest=fingerprint_json(payload),
        report_ciphertext=encrypt_json({}),
        priority=Concern.Priority.URGENT if source.is_urgent else Concern.Priority.ROUTINE,
    )
    return _created(concern, actor)


@transaction.atomic
def ensure_message_concern(message):
    # Staff replies never fabricate a new member concern.
    if message.sender.role != User.Role.MEMBER:
        return None
    actor = _lock_actor(message.sender, member=True)
    conversation = (
        Conversation.objects.select_for_update(of=("self",))
        .only(
            "id",
            "member_id",
            "category",
        )
        .get(pk=message.conversation_id)
    )
    if conversation.member_id != actor.pk:
        raise PermissionDenied()
    if conversation.category != Conversation.Category.URGENT:
        return None
    # Repeated helper delivery for the same historical source cannot create work.
    original = Concern.objects.filter(source_message=message).first()
    if original is not None:
        return original
    event = ConcernEvent.objects.filter(related_message=message).select_related("concern").first()
    if event is not None:
        return event.concern
    concern = (
        Concern.objects.select_for_update(of=("self",))
        .filter(
            source_conversation=conversation,
        )
        .exclude(status=Concern.Status.CLOSED)
        .first()
    )
    if concern is not None:
        concern.version += 1
        concern.save(update_fields=["version", "updated_at"])
        _event(
            concern,
            actor,
            ConcernEvent.Action.SOURCE_UPDATE,
            concern.status,
            related_message=message,
        )
        record_event(actor, "crisis.concern.source_updated", concern, {"version": concern.version})
        _notify(concern, "crisis.concern_updated")
        return concern
    payload = {"source_message_id": str(message.pk)}
    concern = Concern.objects.create(
        member=actor,
        origin=Concern.Origin.MESSAGE,
        source_message=message,
        source_conversation=conversation,
        payload_digest=fingerprint_json(payload),
        report_ciphertext=encrypt_json({}),
        priority=Concern.Priority.URGENT,
    )
    return _created(concern, actor, message=message)


def _locked_concern(actor, concern_id):
    reference = get_object_or_404(
        visible_concerns(actor).only("id", "source_conversation_id"), pk=concern_id
    )
    if reference.source_conversation_id:
        Conversation.objects.select_for_update(of=("self",)).only("id").get(
            pk=reference.source_conversation_id
        )
    return get_object_or_404(
        visible_concerns(actor)
        .select_for_update(of=("self",))
        .defer("report_ciphertext", "payload_digest"),
        pk=concern_id,
    )


def lock_staff_access(actor, concern_id):
    """Freeze current object authorization before both new writes and replay."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Concern access locks require an atomic transaction.")
    concern = _locked_concern(actor, concern_id)
    _lock_assignments(actor, concern.member_id)
    return concern


def _requires_clinical(concern):
    return concern.priority == Concern.Priority.URGENT or concern.escalated_at is not None


@transaction.atomic
def act_on_concern(
    *,
    actor,
    concern_id,
    expected_version,
    action,
    assigned_to=None,
    note="",
    follow_up_kind="",
    resolution_code="",
):
    actor = _lock_actor(actor)
    concern = _locked_concern(actor, concern_id)
    if concern.version != expected_version:
        raise ConcernConflict()
    previous = concern.status
    recipient_id = assigned_to
    if action == ConcernEvent.Action.REOPEN and concern.escalated_at is not None:
        recipient_id = recipient_id or concern.assigned_to_id
    if recipient_id is not None:
        clinical = action == ConcernEvent.Action.ESCALATE or concern.escalated_at is not None
        lock_staff_recipient(
            concern.member_id, recipient_id, {User.Role.CLINICAL} if clinical else STAFF_ROLES
        )
    _lock_assignments(actor, concern.member_id, recipient_id)
    if action == ConcernEvent.Action.REOPEN:
        if concern.status != Concern.Status.CLOSED:
            raise ConcernConflict("Only closed concerns can be reopened.")
        if (
            concern.source_conversation_id
            and Concern.objects.filter(
                source_conversation_id=concern.source_conversation_id,
            )
            .exclude(pk=concern.pk)
            .exclude(status=Concern.Status.CLOSED)
            .exists()
        ):
            raise ConcernConflict("An open concern already tracks this conversation.")
        if concern.escalated_at is not None:
            if recipient_id is None:
                raise ValidationError({"assigned_to": "A clinical recipient is required."})
            concern.assigned_to_id = recipient_id
            concern.status = Concern.Status.ESCALATED
        else:
            if assigned_to is not None:
                concern.assigned_to_id = assigned_to
            concern.status = (
                Concern.Status.ASSIGNED if concern.assigned_to_id else Concern.Status.NEW
            )
        concern.closed_at = None
    else:
        if concern.status == Concern.Status.CLOSED:
            raise ConcernConflict("Reopen this concern before updating it.")
        if action == ConcernEvent.Action.ASSIGN:
            if assigned_to is None:
                raise ValidationError({"assigned_to": "An active staff recipient is required."})
            concern.assigned_to_id = assigned_to
            concern.status = (
                Concern.Status.ESCALATED if concern.escalated_at else Concern.Status.ASSIGNED
            )
        elif action == ConcernEvent.Action.ESCALATE:
            if assigned_to is None:
                raise ValidationError({"assigned_to": "An active clinical recipient is required."})
            concern.assigned_to_id = assigned_to
            concern.escalated_at = concern.escalated_at or timezone.now()
            concern.status = Concern.Status.ESCALATED
        elif action == ConcernEvent.Action.FOLLOW_UP:
            if follow_up_kind not in ConcernEvent.FollowUpKind.values:
                raise ValidationError({"follow_up_kind": "Choose a follow-up type."})
            if (
                follow_up_kind == ConcernEvent.FollowUpKind.INTERVENTION
                and actor.role != User.Role.CLINICAL
            ):
                raise PermissionDenied("Clinical personnel must record interventions.")
        elif action == ConcernEvent.Action.CLOSE:
            if _requires_clinical(concern) and actor.role != User.Role.CLINICAL:
                raise PermissionDenied(
                    "Clinical personnel must close urgent or escalated concerns."
                )
            concern.status = Concern.Status.CLOSED
            concern.closed_at = timezone.now()
        else:
            raise ValidationError({"action": "Unsupported action."})
    if (
        action
        in {
            ConcernEvent.Action.ESCALATE,
            ConcernEvent.Action.FOLLOW_UP,
            ConcernEvent.Action.CLOSE,
            ConcernEvent.Action.REOPEN,
        }
        and not note.strip()
    ):
        raise ValidationError({"note": "Document the action before continuing."})
    if action == ConcernEvent.Action.CLOSE and not resolution_code:
        raise ValidationError({"resolution_code": "A resolution code is required."})
    concern.version += 1
    try:
        with transaction.atomic():
            concern.save(
                update_fields=[
                    "status",
                    "assigned_to",
                    "version",
                    "escalated_at",
                    "closed_at",
                    "updated_at",
                ]
            )
    except IntegrityError as error:
        name = getattr(getattr(error.__cause__, "diag", None), "constraint_name", None)
        if name == "crisis_one_open_conversation":
            raise ConcernConflict("An open concern already tracks this conversation.") from error
        raise
    _event(
        concern,
        actor,
        action,
        previous,
        note=note,
        resolution_code=resolution_code,
        follow_up_kind=follow_up_kind,
    )
    record_event(
        actor,
        f"crisis.concern.{action}",
        concern,
        {"status": concern.status, "version": concern.version},
    )
    _notify(
        concern,
        "crisis.concern_escalated"
        if action == ConcernEvent.Action.ESCALATE
        else "crisis.concern_updated",
    )
    return concern
