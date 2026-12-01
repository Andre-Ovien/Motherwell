"""Read-only staff inbox using the existing notification source authorization."""

from django.http import Http404
from django.urls import reverse
from django.views.decorators.http import require_GET

from notifications.models import Notification
from notifications.routing import visible_notifications

from .care_requests import QueueUnavailable, read_queue
from .common import capabilities, paginate, render_page, staff_required

DESTINATIONS = {
    "enrollment": (
        "Enrollment update",
        "An assigned member’s enrollment record has an update.",
        "enrollment_detail",
        "members",
    ),
    "checkin": (
        "Wellness update",
        "An assigned member’s wellness record has an update.",
        "care_checkin",
        "heart",
    ),
    "concern": (
        "Concern update",
        "An assigned member’s concern record has an update.",
        "care_concern",
        "concern",
    ),
    "message": (
        "Earlier care message",
        "This update refers to earlier server-stored message history.",
        "care_conversation",
        "message",
    ),
    "community_report": (
        "Community report",
        "A report is available in your moderation workspace.",
        "moderation_report",
        "flag",
    ),
    "community_post": (
        "Community discussion",
        "A discussion update is available for moderation.",
        "moderation_post",
        "community",
    ),
    "session": (
        "Group session update",
        "A session you host has an update.",
        "moderation_session",
        "calendar",
    ),
}


def _presentation(row):
    content = DESTINATIONS.get(row.target_type)
    target = getattr(row, "resolved_target_id", None)
    if row.target_type == "care_call" and target and row.call_member_id:
        return {
            "id": row.pk,
            "title": "Care call",
            "description": "Open the conversation to view or join the call.",
            "icon": "message",
            "created_at": row.created_at,
            "url": f"{reverse('staff_dashboard:home')}?member={row.call_member_id}&conversation={target}#care-messaging",
        }
    return {
        "id": row.pk,
        "title": content[0] if content else "Workspace update",
        "description": content[1] if content else "An update for your staff account.",
        "icon": content[3] if content else "update",
        "created_at": row.created_at,
        "url": reverse(f"staff_dashboard:{content[2]}", args=[target])
        if content and target is not None
        else None,
    }


@require_GET
@staff_required
def inbox(request):
    # Notification ownership alone is insufficient: the existing routing query
    # also checks expiry, current source version and current staff access.
    rows = visible_notifications(request.user, Notification.objects.filter(recipient=request.user))
    page = paginate(request, rows)
    queue = None
    if capabilities(request.user)["can_care"]:
        try:
            queue = read_queue(request, request.GET.get("care_after"))
        except ValueError:
            raise Http404 from None
        except QueueUnavailable:
            queue = {"unavailable": True}
    return render_page(
        request,
        "staff_dashboard/notifications.html",
        {
            "care_queue": queue,
            "page": page,
            "notification_rows": [_presentation(row) for row in page["items"]],
        },
    )
