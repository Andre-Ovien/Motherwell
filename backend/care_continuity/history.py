"""Resolve history through the member's current assignment and original archive."""

from django.core.exceptions import PermissionDenied

from .outreach import _assignment


def read_assigned_history(staff, member_id, *, read_archive, cursor=None, limit=30):
    """read_archive is the existing authenticated/encrypted history reader on the trusted server."""
    if not 1 <= limit <= 100:
        raise ValueError("Invalid page size")
    original = _assignment(staff, member_id)
    page = read_archive(
        staff_id=staff.pk,
        member_id=member_id,
        assignment_id=original.pk,
        cursor=cursor,
        limit=limit,
    )
    if _assignment(staff, member_id).pk != original.pk:
        raise PermissionDenied
    return page
