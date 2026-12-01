"""Transactional enrollment operations; views never write domain models directly."""

from contextlib import contextmanager

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from core.audit import record_event
from core.crypto import encrypt_json
from core.outbox import enqueue

from .exceptions import EnrollmentConflict
from .models import (
    ConsentDocument,
    ConsentReceipt,
    Enrollment,
    EnrollmentQuestionnaire,
    EnrollmentTransition,
    MemberProfile,
)
from .questionnaires import validate_answers

# Shared policy locks allow concurrent member submissions. Publication takes the
# exclusive variant so a requirement cannot change halfway through a submission.
POLICY_LOCK_NAMESPACE = 1297569102
POLICY_LOCK_KEY = 1


def _require_publisher(actor):
    User = get_user_model()
    if not actor.is_active or actor.role != User.Role.ADMIN:
        raise PermissionDenied()


@contextmanager
def policy_lock(*, shared):
    if not connection.in_atomic_block:
        raise RuntimeError("Enrollment policy locks require an atomic transaction.")
    function = "pg_advisory_xact_lock_shared" if shared else "pg_advisory_xact_lock"
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {function}(%s, %s)", [POLICY_LOCK_NAMESPACE, POLICY_LOCK_KEY])
    yield


def _lock_member(member_id, actor):
    User = get_user_model()
    if actor.pk != member_id:
        locked_actor = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
        if not locked_actor.is_active or locked_actor.role not in {
            User.Role.CARE,
            User.Role.CLINICAL,
            User.Role.ADMIN,
        }:
            raise PermissionDenied()
        # Lock assignment as well: revocation cannot race a permitted mutation.
        from accounts.models import CareAssignment

        assignment = (
            CareAssignment.objects.select_for_update()
            .filter(member_id=member_id, staff_id=actor.pk, is_active=True)
            .first()
        )
        if assignment is None:
            raise NotFound()
    member = (
        User.objects.select_for_update(no_key=True)
        .filter(pk=member_id, role=User.Role.MEMBER)
        .first()
    )
    if member is None:
        raise NotFound()
    if actor.pk == member_id and not member.is_active:
        raise PermissionDenied()
    return member


@transaction.atomic
def publish_consent(document_id, *, actor):
    _require_publisher(actor)
    with policy_lock(shared=False):
        document = ConsentDocument.objects.select_for_update().get(pk=document_id)
        if document.published_at is not None:
            raise EnrollmentConflict("A published document cannot be republished or edited.")
        current = ConsentDocument.objects.filter(
            document_key=document.document_key, is_current=True
        )
        if current.filter(version__gte=document.version).exists():
            raise EnrollmentConflict("A replacement document must have a higher version.")
        current.update(is_current=False)
        document.published_at = timezone.now()
        document.is_current = True
        document.save()
        record_event(
            actor, "enrollment.consent.published", document, {"document_version": document.version}
        )
        return document


@transaction.atomic
def publish_questionnaire(questionnaire_id, *, actor):
    _require_publisher(actor)
    with policy_lock(shared=False):
        questionnaire = EnrollmentQuestionnaire.objects.select_for_update().get(pk=questionnaire_id)
        if questionnaire.published_at is not None:
            raise EnrollmentConflict("A published questionnaire cannot be republished or edited.")
        current = EnrollmentQuestionnaire.objects.filter(is_current=True)
        if current.filter(version__gte=questionnaire.version).exists():
            raise EnrollmentConflict("A replacement questionnaire must have a higher version.")
        current.update(is_current=False)
        questionnaire.published_at = timezone.now()
        questionnaire.is_current = True
        questionnaire.save()
        record_event(
            actor,
            "enrollment.questionnaire.published",
            questionnaire,
            {"version": questionnaire.version},
        )
        return questionnaire


@transaction.atomic
def update_profile(*, actor, data):
    from .serializers import MemberProfileSerializer

    member = _lock_member(actor.pk, actor)
    profile = MemberProfile.objects.filter(member=member).first()
    serializer = MemberProfileSerializer(instance=profile, data=data, partial=profile is not None)
    serializer.is_valid(raise_exception=True)
    expected_version = serializer.validated_data.pop("expected_version")
    if expected_version != (profile.version if profile else 0):
        raise EnrollmentConflict()
    profile = serializer.save(member=member, version=expected_version + 1)
    enrollment, _ = Enrollment.objects.get_or_create(member=member)
    record_event(actor, "enrollment.profile.updated", profile)
    return profile, enrollment


@transaction.atomic
def sign_consent(*, actor, document_id, signed_name):
    with policy_lock(shared=True):
        member = _lock_member(actor.pk, actor)
        document = ConsentDocument.objects.filter(
            pk=document_id, is_current=True, published_at__isnull=False
        ).first()
        if document is None:
            raise NotFound("This consent version is not currently available for signing.")
        # The member row lock serializes signatures, and the unique constraint
        # protects the invariant even if another application bypasses this service.
        receipt = ConsentReceipt.objects.filter(member=member, document=document).first()
        if receipt is not None:
            return receipt, False
        receipt = ConsentReceipt.objects.create(
            member=member,
            document=document,
            document_sha256=document.content_sha256,
            signature_ciphertext=encrypt_json({"signed_name": signed_name, "method": "typed_name"}),
            accepted_at=timezone.now(),
        )
        record_event(
            actor,
            "enrollment.consent.signed",
            receipt,
            {"document_id": str(document.pk), "document_version": document.version},
        )
        return receipt, True


@transaction.atomic
def submit_enrollment(*, actor, questionnaire_id, answers, expected_version):
    with policy_lock(shared=True):
        member = _lock_member(actor.pk, actor)
        if not MemberProfile.objects.filter(member=member).exists():
            raise ValidationError({"profile": "Complete the member profile before enrolling."})
        enrollment, _ = Enrollment.objects.get_or_create(member=member)
        enrollment = Enrollment.objects.select_for_update().get(pk=enrollment.pk)
        if enrollment.version != expected_version:
            raise EnrollmentConflict()
        if enrollment.status != Enrollment.Status.DRAFT:
            raise EnrollmentConflict("Only a draft enrollment can be submitted.")
        questionnaire = EnrollmentQuestionnaire.objects.filter(
            pk=questionnaire_id, is_current=True, published_at__isnull=False
        ).first()
        if questionnaire is None:
            raise ValidationError({"questionnaire_id": "Use the current published questionnaire."})
        try:
            validate_answers(questionnaire.questions, answers)
        except DjangoValidationError as error:
            detail = error.message_dict if hasattr(error, "message_dict") else error.messages
            raise ValidationError({"answers": detail}) from error

        required = list(
            ConsentDocument.objects.filter(is_current=True, is_required=True).values_list(
                "pk", flat=True
            )
        )
        # The production enrollment gate stays closed until the program owner
        # publishes its required consent package; empty configuration is not consent.
        if not required:
            raise ValidationError({"consents": "Program enrollment is not configured yet."})
        signed = ConsentReceipt.objects.filter(member=member, document_id__in=required).count()
        if signed != len(required):
            raise ValidationError({"consents": "Sign all current required consent documents."})

        enrollment.status = Enrollment.Status.SUBMITTED
        enrollment.version += 1
        enrollment.questionnaire = questionnaire
        enrollment.answers_ciphertext = encrypt_json(answers)
        enrollment.submitted_at = timezone.now()
        enrollment.save(
            update_fields=[
                "status",
                "version",
                "questionnaire",
                "answers_ciphertext",
                "submitted_at",
                "updated_at",
            ]
        )
        EnrollmentTransition.objects.create(
            enrollment=enrollment,
            actor=actor,
            from_status=Enrollment.Status.DRAFT,
            to_status=enrollment.status,
            version=enrollment.version,
        )
        record_event(
            actor,
            "enrollment.submitted",
            enrollment,
            {"status": enrollment.status, "version": enrollment.version},
        )
        enqueue(
            "enrollment.submitted",
            {"enrollment_id": str(enrollment.pk)},
            dedupe_key=f"enrollment:{enrollment.pk}:{enrollment.version}",
        )
        return enrollment


TRANSITIONS = {
    Enrollment.Status.SUBMITTED: {Enrollment.Status.APPROVED, Enrollment.Status.SUSPENDED},
    Enrollment.Status.APPROVED: {Enrollment.Status.SUSPENDED, Enrollment.Status.COMPLETED},
    Enrollment.Status.SUSPENDED: {Enrollment.Status.APPROVED, Enrollment.Status.COMPLETED},
}


@transaction.atomic
def transition_enrollment(*, actor, enrollment_id, status, expected_version, reason=""):
    User = get_user_model()
    if actor.role not in {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}:
        raise PermissionDenied()
    member_id = (
        Enrollment.objects.filter(pk=enrollment_id).values_list("member_id", flat=True).first()
    )
    if member_id is None:
        raise NotFound()
    _lock_member(member_id, actor)
    enrollment = Enrollment.objects.select_for_update().get(pk=enrollment_id)
    from community.policy import policy_lock as community_policy_lock

    # Member/user and enrollment locks precede the community gate. Member entry
    # already locks its own user first; eligibility checks under the gate use
    # ordinary SELECTs rather than a reverse enrollment-row lock.
    with community_policy_lock():
        if enrollment.version != expected_version:
            raise EnrollmentConflict()
        if status not in TRANSITIONS.get(enrollment.status, set()):
            raise EnrollmentConflict("This enrollment transition is not allowed.")
        previous = enrollment.status
        enrollment.status = status
        enrollment.version += 1
        if status == Enrollment.Status.APPROVED:
            enrollment.approved_at = timezone.now()
        enrollment.save(update_fields=["status", "version", "approved_at", "updated_at"])
        EnrollmentTransition.objects.create(
            enrollment=enrollment,
            actor=actor,
            from_status=previous,
            to_status=status,
            version=enrollment.version,
            reason_ciphertext=encrypt_json({"reason": reason}) if reason else "",
        )
        record_event(
            actor,
            "enrollment.status.changed",
            enrollment,
            {"status": enrollment.status, "version": enrollment.version},
        )
        enqueue(
            "enrollment.status_changed",
            {
                "enrollment_id": str(enrollment.pk),
                "status": status,
                "version": enrollment.version,
            },
            dedupe_key=f"enrollment:{enrollment.pk}:{enrollment.version}",
        )
        if status != Enrollment.Status.APPROVED:
            from video.services import invalidate_community_user

            invalidate_community_user(member_id, reason_code="enrollment_changed")
        return enrollment
