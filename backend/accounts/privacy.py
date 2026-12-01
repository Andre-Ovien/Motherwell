"""Retention-aware closure review, with no unreviewed destruction of records."""

import hmac

from django.db import DatabaseError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from core.access import RecipientBusy
from core.audit import record_event
from core.crypto import encrypt_json, fingerprint_json

from .models import AccountClosureEvent, AccountClosureRequest, User
from .privacy_serializers import ClosureActionSerializer, CreateClosureRequestSerializer


class ClosureConflict(APIException):
    status_code = 409
    default_detail = "The closure request changed. Reload before trying again."
    default_code = "closure_conflict"


def require_admin(actor):
    if not actor.is_active or actor.email_verified_at is None or actor.role != User.Role.ADMIN:
        raise PermissionDenied("Administrator access is required.")
    return actor


def _event(row, actor, action, previous="", note=""):
    AccountClosureEvent.objects.create(
        request=row,
        actor=actor,
        action=action,
        from_status=previous,
        to_status=row.status,
        version=row.version,
        evidence_ciphertext=encrypt_json({"note": note}),
    )
    record_event(
        actor, f"account.closure.{action}", row, {"status": row.status, "version": row.version}
    )


@transaction.atomic
def create_request(
    *, actor, submission_id, current_password, acknowledge_retention, reason="", reuse_open=False
):
    validator = CreateClosureRequestSerializer(
        data={
            "submission_id": submission_id,
            "current_password": current_password,
            "acknowledge_retention": acknowledge_retention,
            "reason": reason,
        }
    )
    validator.is_valid(raise_exception=True)
    values = validator.validated_data
    actor = get_object_or_404(User.objects.select_for_update(no_key=True), pk=actor.pk)
    if (
        not actor.is_active
        or actor.role != User.Role.MEMBER
        or actor.email_verified_at is None
        or actor.is_staff
        or actor.is_superuser
    ):
        raise PermissionDenied("An active verified member account is required.")
    if not actor.check_password(values["current_password"]):
        raise ValidationError({"current_password": "The current password is incorrect."})
    digest = fingerprint_json({"reason": values["reason"], "acknowledge_retention": True})
    existing = AccountClosureRequest.objects.filter(
        member=actor, submission_id=values["submission_id"]
    ).first()
    if existing:
        if not hmac.compare_digest(existing.payload_digest, digest):
            raise ClosureConflict("Submission ID was used for a different request.")
        return existing, False
    pending = AccountClosureRequest.objects.filter(
        member=actor, status__in=["submitted", "in_review"]
    )
    if reuse_open:
        # The browser flow can have more than one form open at a time. The
        # member lock and password check above also protect this receipt.
        existing = pending.first()
        if existing is not None:
            return existing, False
    elif pending.exists():
        raise ClosureConflict("There is already an open closure request. Review its status.")
    row = AccountClosureRequest.objects.create(
        member=actor,
        submission_id=values["submission_id"],
        payload_digest=digest,
        reason_ciphertext=encrypt_json({"reason": values["reason"], "acknowledge_retention": True}),
    )
    _event(row, actor, "submitted")
    return row, True


def _lock_member(member_id):
    # Two administrators must not both hold shared member locks then deadlock
    # while one attempts account disablement. The target lock is nonblocking.
    try:
        with transaction.atomic():
            member = User.objects.select_for_update(no_key=True, nowait=True).get(pk=member_id)
    except DatabaseError as error:
        if getattr(error.__cause__, "sqlstate", None) == "55P03":
            raise RecipientBusy() from None
        raise
    if member.role != User.Role.MEMBER:
        raise ClosureConflict("The request no longer belongs to a member account.")
    return member


@transaction.atomic
def review_request(*, actor, request_id, expected_version, action, note):
    validator = ClosureActionSerializer(
        data={"expected_version": expected_version, "action": action, "note": note}
    )
    validator.is_valid(raise_exception=True)
    values = validator.validated_data
    actor = require_admin(
        get_object_or_404(User.objects.select_for_update(no_key=True), pk=actor.pk)
    )
    source = get_object_or_404(AccountClosureRequest.objects.only("member_id"), pk=request_id)
    member = _lock_member(source.member_id)
    row = get_object_or_404(AccountClosureRequest.objects.select_for_update(), pk=request_id)
    if row.version != values["expected_version"]:
        raise ClosureConflict()
    if row.status not in ["submitted", "in_review"]:
        raise ClosureConflict("This request already has a final decision.")
    previous = row.status
    if action == "start_review":
        if previous != "submitted":
            raise ClosureConflict("This request is already under review.")
        row.status = AccountClosureRequest.Status.IN_REVIEW
    else:
        row.status = (
            AccountClosureRequest.Status.CLOSED_RETAINED
            if action == "close_retained"
            else AccountClosureRequest.Status.DECLINED
        )
        row.decided_by = actor
        row.decided_at = timezone.now()
        row.result_ciphertext = encrypt_json({"note": values["note"]})
        if action == "close_retained" and member.is_active:
            member.is_active = False
            member.profile_version += 1
            # Existing database guards atomically revoke sessions, challenges,
            # push bindings and video eligibility. Evidence is retained.
            member.save(update_fields=["is_active", "profile_version", "updated_at"])
    row.version += 1
    row.save(
        update_fields=[
            "status",
            "version",
            "decided_by",
            "decided_at",
            "result_ciphertext",
            "updated_at",
        ]
    )
    _event(row, actor, action, previous, values["note"])
    return row
