"""Optional local preview portraits; no account records or uploads are changed."""

import re

from django.conf import settings
from django.contrib.staticfiles import finders

PORTRAIT_PATH = re.compile(
    r"staff_dashboard/portraits/(?:member-\d{2}|staff-\d{2})-v\d+\.(?:jpg|png)"
)


def attach_preview_portraits(request, context):
    mapping = getattr(settings, "STAFF_PREVIEW_PORTRAITS", {})
    if not isinstance(mapping, dict) or not mapping:
        return
    users = [request.user, context.get("selected_member")]
    users.extend(context.get("workspace_members", []))
    for user in users:
        if user is None or not getattr(user, "is_authenticated", False):
            continue
        path = mapping.get(user.email.casefold(), "")
        if isinstance(path, str) and PORTRAIT_PATH.fullmatch(path) and finders.find(path):
            user.dashboard_portrait = path
