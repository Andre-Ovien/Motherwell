"""Bounded projections of connection evidence, separate from reservations."""

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied

from accounts.models import User
from core.access import visible_member_ids
from video.models import VideoAdmission


def assigned_participation_member(actor, member_id):
    current = User.objects.filter(
        pk=getattr(actor, "pk", None),
        is_active=True,
        email_verified_at__isnull=False,
        role__in={User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN},
    ).first()
    if current is None:
        raise PermissionDenied("Current staff access is required.")
    return get_object_or_404(
        User.objects.filter(role=User.Role.MEMBER, pk__in=visible_member_ids(current)),
        pk=member_id,
    )


def participation_records(member_id):
    # No registration join: reserving a place is not evidence of connecting or
    # being admitted. Only this member's attempts and public session labels are
    # selected; opaque identities/provider SIDs are deliberately absent.
    return (
        VideoAdmission.objects.filter(user_id=member_id, is_host=False)
        .select_related("session")
        .only(
            "id",
            "created_at",
            "status",
            "connected_at",
            "admitted_at",
            "revoked_at",
            "session_id",
            "session__title",
            "session__starts_at",
            "session__ends_at",
            "session__display_timezone",
        )
    )
