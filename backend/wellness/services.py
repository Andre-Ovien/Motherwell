import hmac
import json
from contextlib import contextmanager

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connection, transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from accounts.models import CareAssignment, User
from core.access import lock_staff_recipient, visible_member_ids
from core.audit import record_event
from core.crypto import encrypt_json, fingerprint_json
from core.outbox import enqueue
from core.questionnaires import validate_answers

from .exceptions import WellnessConflict
from .models import CheckIn, CheckInTemplate, ReviewEvent
from .rules import evaluate_rules, validate_rules

POLICY_NAMESPACE = 1297569102
POLICY_KEY = 2
STAFF_ROLES = {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}


@contextmanager
def policy_lock(*, shared):
    if not connection.in_atomic_block:
        raise RuntimeError("Wellness policy locks require an atomic transaction.")
    function = "pg_advisory_xact_lock_shared" if shared else "pg_advisory_xact_lock"
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {function}(%s, %s)", [POLICY_NAMESPACE, POLICY_KEY])
    yield


def visible_check_ins(actor):
    return CheckIn.objects.filter(member_id__in=visible_member_ids(actor)).annotate(
        concern_id=F("crisis_concern__id")
    )


@transaction.atomic
def publish_template(template_id, *, actor):
    actor = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    if not actor.is_active or actor.email_verified_at is None or actor.role != User.Role.CLINICAL:
        raise PermissionDenied("An active clinical approver is required.")
    with policy_lock(shared=False):
        template = get_object_or_404(CheckInTemplate.objects.select_for_update(), pk=template_id)
        if template.published_at is not None:
            raise WellnessConflict("A published template cannot be republished.")
        validate_rules(template.questions, template.flag_rules)
        current = CheckInTemplate.objects.filter(is_current=True)
        if current.filter(version__gte=template.version).exists():
            raise WellnessConflict("A replacement template must have a higher version.")
        current.update(is_current=False)
        template.approved_by = actor
        template.published_at = timezone.now()
        template.is_current = True
        template.save()
        record_event(actor, "wellness.template.published", template, {"version": template.version})
        return template


@transaction.atomic
def submit_check_in(
    *, actor, template_id, submission_id, answers, comment="", support_requested=False
):
    member = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    if not member.is_active or member.role != User.Role.MEMBER:
        raise PermissionDenied()
    digest = fingerprint_json(
        {
            "template_id": str(template_id),
            "answers": answers,
            "comment": comment,
            "support_requested": support_requested,
        }
    )
    existing = (
        CheckIn.objects.filter(member=member, submission_id=submission_id)
        .annotate(concern_id=F("crisis_concern__id"))
        .first()
    )
    if existing:
        if not hmac.compare_digest(existing.payload_digest, digest):
            raise WellnessConflict("The submission identifier belongs to a different check-in.")
        return existing, False
    if len(json.dumps({"answers": answers, "comment": comment}).encode()) > 48 * 1024:
        raise ValidationError("Check-in answers and comments must not exceed 48 KiB.")
    with policy_lock(shared=True):
        template = CheckInTemplate.objects.filter(
            pk=template_id, is_current=True, published_at__isnull=False
        ).first()
        if template is None:
            raise ValidationError({"template_id": "Use the current published check-in template."})
        try:
            validate_answers(template.questions, answers)
        except DjangoValidationError as error:
            detail = error.message_dict if hasattr(error, "message_dict") else error.messages
            raise ValidationError({"answers": detail}) from error
        flagged, urgent = evaluate_rules(template.flag_rules, answers)
        check_in = CheckIn.objects.create(
            member=member,
            template=template,
            submission_id=submission_id,
            payload_digest=digest,
            answers_ciphertext=encrypt_json(answers),
            comment_ciphertext=encrypt_json({"comment": comment}) if comment else "",
            support_requested=support_requested,
            flagged_for_review=flagged or support_requested,
            is_urgent=urgent,
        )
        record_event(member, "wellness.checkin.submitted", check_in)
        enqueue(
            "wellness.checkin_submitted",
            {"check_in_id": str(check_in.pk)},
            dedupe_key=f"checkin:{check_in.pk}",
        )
        check_in.concern_id = None
        if support_requested or urgent:
            from crisis.services import ensure_checkin_concern

            concern = ensure_checkin_concern(check_in)
            check_in.concern_id = concern.pk if concern else None
        return check_in, True


def _lock_assignments(actor, member_id, assigned_to=None):
    staff_ids = {actor.pk}
    if assigned_to:
        lock_staff_recipient(member_id, assigned_to, STAFF_ROLES)
        staff_ids.add(assigned_to)
    assignments = {
        row.staff_id: row
        for row in CareAssignment.objects.select_for_update(of=("self",))
        .filter(member_id=member_id, staff_id__in=staff_ids, is_active=True)
        .order_by("staff_id")
    }
    if actor.pk not in assignments:
        raise NotFound()
    if assigned_to:
        target = assignments.get(assigned_to)
        if target is None:
            raise ValidationError(
                {"assigned_to": "Choose an active care team member assigned to this member."}
            )


@transaction.atomic
def review_check_in(*, actor, check_in_id, expected_version, action, assigned_to=None, note=""):
    actor = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    if not actor.is_active or actor.role not in STAFF_ROLES:
        raise PermissionDenied()
    check_in = get_object_or_404(
        visible_check_ins(actor).select_for_update(of=("self",)), pk=check_in_id
    )
    _lock_assignments(actor, check_in.member_id, assigned_to if action == "assign" else None)
    if check_in.version != expected_version:
        raise WellnessConflict()
    before = check_in.review_status
    if action == "assign":
        if before == CheckIn.ReviewStatus.REVIEWED:
            raise WellnessConflict("Reopen this check-in before reassigning it.")
        check_in.assigned_to_id = assigned_to
    elif action == "start":
        if before != CheckIn.ReviewStatus.PENDING:
            raise WellnessConflict("Only a pending check-in can enter review.")
        check_in.review_status = CheckIn.ReviewStatus.IN_REVIEW
        check_in.assigned_to = actor
    elif action == "complete":
        if before == CheckIn.ReviewStatus.REVIEWED:
            raise WellnessConflict("This check-in is already reviewed.")
        if check_in.is_urgent and actor.role != User.Role.CLINICAL:
            raise PermissionDenied("Urgent check-ins require clinical review.")
        if not note.strip():
            raise ValidationError({"note": "Document the review outcome."})
        check_in.review_status = CheckIn.ReviewStatus.REVIEWED
        check_in.reviewed_by = actor
        check_in.reviewed_at = timezone.now()
    elif action == "reopen":
        if before != CheckIn.ReviewStatus.REVIEWED:
            raise WellnessConflict("Only a reviewed check-in can be reopened.")
        if not note.strip():
            raise ValidationError({"note": "Document why another review is required."})
        check_in.review_status = CheckIn.ReviewStatus.PENDING
        check_in.reviewed_by = None
        check_in.reviewed_at = None
    else:
        raise ValidationError({"action": "Unsupported review action."})
    check_in.version += 1
    check_in.save(
        update_fields=[
            "assigned_to",
            "review_status",
            "reviewed_by",
            "reviewed_at",
            "version",
            "updated_at",
        ]
    )
    ReviewEvent.objects.create(
        check_in=check_in,
        actor=actor,
        action=action,
        from_status=before,
        to_status=check_in.review_status,
        assigned_to=check_in.assigned_to,
        version=check_in.version,
        note_ciphertext=encrypt_json({"note": note}) if note else "",
    )
    record_event(
        actor,
        "wellness.checkin.reviewed",
        check_in,
        {"status": check_in.review_status, "version": check_in.version},
    )
    enqueue(
        "wellness.review_changed",
        {"check_in_id": str(check_in.pk), "version": check_in.version},
        dedupe_key=f"checkin-review:{check_in.pk}:{check_in.version}",
    )
    return check_in
