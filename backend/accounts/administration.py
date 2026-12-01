"""Least-privilege account administration; clinical records stay assignment scoped."""

import secrets
from contextlib import contextmanager

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from accounts.authentication import token_digest
from accounts.models import CareAssignment, User
from accounts.services import request_password_reset
from community.models import CommunityModerator
from community.policy import policy_lock
from community.services import set_moderator
from core.access import RecipientBusy, lock_user_eligibility
from core.audit import record_event
from core.outbox import enqueue
from core.public_urls import staff_origin

STAFF_ROLES = {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}


class AccountConflict(APIException):
    status_code = 409
    default_detail = "The account changed. Reload and review the current version."


def require_admin(actor):
    if not actor.is_active or actor.email_verified_at is None or actor.role != User.Role.ADMIN:
        raise PermissionDenied("An active verified administrator is required.")


@contextmanager
def _gate():
    # Actor/session locks precede this gate. Target locks are NOWAIT so two
    # administrators acting on each other cannot deadlock across actor locks.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s,%s)", [1297569105, 8])
    yield


def _actor(actor):
    current = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    require_admin(current)
    return current


def _target(user_id):
    try:
        with transaction.atomic():
            row = (
                User.objects.select_for_update(no_key=True, nowait=True).filter(pk=user_id).first()
            )
    except DatabaseError as error:
        if getattr(error.__cause__, "sqlstate", None) == "55P03":
            raise RecipientBusy() from None
        raise
    if row is None:
        raise ValidationError("Select an existing account.")
    return row


def _version(target, expected_version):
    if target.profile_version != expected_version:
        raise AccountConflict()


@transaction.atomic
def update_account(*, actor, user_id, expected_version, first_name, last_name, is_active, role):
    actor = _actor(actor)
    with _gate():
        target = _target(user_id)
        _version(target, expected_version)
        if is_active and target.dashboard_hidden_at is not None:
            raise ValidationError(
                "A hidden account cannot be enabled through account administration."
            )
        if role not in User.Role.values:
            raise ValidationError("Choose a supported role.")
        if (target.role == User.Role.MEMBER) != (role == User.Role.MEMBER):
            raise ValidationError("Member and staff accounts cannot be converted into one another.")
        security_change = role != target.role or is_active != target.is_active
        if target.pk == actor.pk and security_change:
            raise ValidationError("Another administrator must change your access.")
        if target.is_superuser and role != User.Role.ADMIN:
            raise ValidationError("A superuser role can only be changed through trusted recovery.")
        if target.role == User.Role.ADMIN and (role != User.Role.ADMIN or not is_active):
            other_admin = (
                User.objects.filter(
                    role=User.Role.ADMIN,
                    is_active=True,
                    email_verified_at__isnull=False,
                    mfa_device__confirmed_at__isnull=False,
                )
                .exclude(pk=target.pk)
                .exists()
            )
            if not other_admin:
                raise ValidationError("Retain another active administrator with confirmed MFA.")
        # A retention-reviewed closure cannot be undone through generic enable.
        from accounts.models import AccountClosureRequest

        if (
            is_active
            and not target.is_active
            and AccountClosureRequest.objects.filter(
                member=target, status="closed_retained"
            ).exists()
        ):
            raise ValidationError(
                "A closed account cannot be reopened through account administration."
            )
        target.first_name, target.last_name = first_name, last_name
        target.is_active, target.role = is_active, role
        target.is_staff = role in STAFF_ROLES
        target.profile_version += 1
        target.save(
            update_fields=[
                "first_name",
                "last_name",
                "is_active",
                "role",
                "is_staff",
                "profile_version",
                "updated_at",
            ]
        )
        record_event(
            actor,
            "accounts.administration.updated",
            target,
            {
                "version": target.profile_version,
                "status": "active" if target.is_active else "inactive",
                "category": target.role,
            },
        )
        return target


@transaction.atomic
def hide_account_from_dashboard(*, actor, user_id, expected_version):
    actor = _actor(actor)
    with _gate():
        target = _target(user_id)
        _version(target, expected_version)
        if target.is_active:
            raise ValidationError("Disable the account before hiding it from the dashboard.")
        if target.dashboard_hidden_at is None:
            target.dashboard_hidden_at = timezone.now()
            target.profile_version += 1
            target.save(update_fields=["dashboard_hidden_at", "profile_version", "updated_at"])
            record_event(actor, "accounts.administration.dashboard_hidden", target)
        return target


@transaction.atomic
def invite_staff(*, actor, email, first_name, last_name, role):
    actor = _actor(actor)
    if role not in STAFF_ROLES:
        raise ValidationError("Choose a staff role.")
    # Never expose a bootstrap password. Only the recipient of the one-use reset
    # email can choose credentials, and staff MFA is still mandatory before entry.
    try:
        with transaction.atomic():
            target = User.objects.create_user(
                email=email,
                password=secrets.token_urlsafe(64),
                first_name=first_name,
                last_name=last_name,
                role=role,
                is_staff=True,
            )
    except IntegrityError:
        raise ValidationError({"email": "An account already uses this email address."}) from None
    _enqueue_staff_setup(target)
    record_event(actor, "accounts.staff.invited", target, {"category": role})
    return target


@transaction.atomic
def resend_staff_setup(*, actor, user_id, expected_version):
    actor = _actor(actor)
    target = _target(user_id)
    _version(target, expected_version)
    if not target.is_active or target.role not in STAFF_ROLES:
        raise ValidationError("Select an active staff account.")
    if target.email_verified_at is None:
        _enqueue_staff_setup(target)
    else:
        request_password_reset(target.email)
    record_event(actor, "accounts.staff.setup_requested", target)
    return target


def _enqueue_staff_setup(target):
    try:
        staff_origin(
            settings.PUBLIC_STAFF_URL,
            settings.ALLOWED_HOSTS,
            allow_local_http=settings.DEBUG or settings.LOCAL_DEVELOPMENT,
        )
    except ValueError:
        error = APIException("Staff password setup is temporarily unavailable.")
        error.status_code = 503
        raise error from None
    token = default_token_generator.make_token(target)
    enqueue(
        topic="accounts.reset_password",
        payload={"user_id": str(target.pk), "token": token},
        dedupe_key=f"reset:{target.pk}:{token_digest(token)}",
    )


@transaction.atomic
def change_assignment(
    *, actor, member_id, staff_id, expected_active, is_active, expected_updated_at=None
):
    actor = _actor(actor)
    # Shared recipient locks serialize eligibility changes and use NOWAIT to
    # avoid reciprocal administrator actor-lock deadlocks.
    users = {pk: lock_user_eligibility(pk) for pk in sorted({member_id, staff_id})}
    member, staff = users[member_id], users[staff_id]
    if member.role != User.Role.MEMBER or staff.role not in STAFF_ROLES:
        raise ValidationError("Choose a member and eligible staff account.")
    if is_active and any(
        not user.is_active or user.email_verified_at is None for user in users.values()
    ):
        raise ValidationError("Activate assignments only for active verified accounts.")
    # Serializes missing-row creation with all dashboard assignment mutations;
    # the unique constraint remains authoritative against trusted CLI writers.
    with _gate():
        row = CareAssignment.objects.select_for_update().filter(member=member, staff=staff).first()
        actual = bool(row and row.is_active)
        if actual != expected_active or (row.updated_at if row else None) != expected_updated_at:
            raise AccountConflict()
        if row is None:
            if not is_active:
                return None
            row, created = CareAssignment.objects.get_or_create(member=member, staff=staff)
            if not created:
                row = CareAssignment.objects.select_for_update().get(pk=row.pk)
                if row.is_active != expected_active:
                    raise AccountConflict()
        if row.is_active != is_active:
            row.is_active = is_active
            row.save(update_fields=["is_active", "updated_at"])
        record_event(
            actor,
            "accounts.care_assignment.changed",
            row,
            {
                "member_id": str(member.pk),
                "assigned_to": str(staff.pk),
                "status": "active" if is_active else "inactive",
                "reason_code": "dashboard",
            },
        )
        return row


@transaction.atomic
def change_moderator(*, actor, user_id, expected_version, is_active):
    actor = _actor(actor)
    # User -> community policy -> grant follows the existing domain lock order.
    lock_user_eligibility(user_id)
    with policy_lock():
        current = CommunityModerator.objects.select_for_update().filter(user_id=user_id).first()
        if (current.version if current else 0) != expected_version:
            raise AccountConflict()
        return set_moderator(actor=actor, user_id=user_id, is_active=is_active)[0]
