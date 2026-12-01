from contextlib import contextmanager

from django.db import connection
from django.db.models import Case, Exists, F, OuterRef, Q, UUIDField, When
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from accounts.models import User

from .models import (
    CommunityBlock,
    CommunityModerator,
    CommunityParticipation,
    CommunityRestriction,
)

STAFF_ROLES = {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}


@contextmanager
def policy_lock():
    if not connection.in_atomic_block:
        raise RuntimeError("Community policy locks require an atomic transaction.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s,%s)", [1297569105, 1])
    yield


def require_member(actor, *, require_participation=True):
    suspension = CommunityRestriction.objects.filter(
        user_id=OuterRef("pk"), is_suspended=True
    ).filter(Q(suspended_until__isnull=True) | Q(suspended_until__gt=timezone.now()))
    opted_out = CommunityParticipation.objects.filter(user_id=OuterRef("pk"), is_active=False)
    user = (
        User.objects.only("id", "role", "is_active", "email_verified_at")
        .filter(pk=getattr(actor, "pk", None))
        .annotate(
            community_suspended=Exists(suspension),
            community_opted_out=Exists(opted_out),
        )
        .first()
    )
    if (
        user is None
        or not user.is_active
        or user.email_verified_at is None
        or user.role != User.Role.MEMBER
        or user.community_suspended
    ):
        raise PermissionDenied("Community access is unavailable for this account.")
    if require_participation and user.community_opted_out:
        raise PermissionDenied(
            "Join the community before participating.", code="community_not_joined"
        )
    return user


def require_audio_member(actor):
    """Audio Spaces have their own participation and host controls."""
    return require_member(actor)


def is_moderator(actor):
    return bool(
        getattr(actor, "pk", None)
        and CommunityModerator.objects.filter(
            user_id=actor.pk,
            is_active=True,
            user__is_active=True,
            user__email_verified_at__isnull=False,
            user__role__in=STAFF_ROLES,
        ).exists()
    )


def require_moderator(actor):
    user = (
        User.objects.only("id", "role", "is_active", "email_verified_at")
        .filter(
            pk=getattr(actor, "pk", None),
            is_active=True,
            email_verified_at__isnull=False,
            role__in=STAFF_ROLES,
            community_moderator__is_active=True,
        )
        .first()
    )
    if user is None:
        raise PermissionDenied("An active community moderator grant is required.")
    return user


def blocked_member_ids(actor):
    return (
        CommunityBlock.objects.filter(is_active=True)
        .filter(Q(blocker_id=actor.pk) | Q(blocked_id=actor.pk))
        .annotate(
            other_id=Case(
                When(blocker_id=actor.pk, then=F("blocked_id")),
                default=F("blocker_id"),
                output_field=UUIDField(),
            ),
        )
        .values("other_id")
    )


def members_are_blocked(first_id, second_id):
    return (
        CommunityBlock.objects.filter(is_active=True)
        .filter(
            Q(blocker_id=first_id, blocked_id=second_id)
            | Q(blocker_id=second_id, blocked_id=first_id)
        )
        .exists()
    )
