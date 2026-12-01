"""Launch the direct Node moderation surface without proxying member content."""

from functools import wraps
from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponseRedirect, JsonResponse

from community.policy import require_moderator

from .common import staff_required


def community_content_view(legacy_view, *, reports=False):
    @wraps(legacy_view)
    @staff_required
    def routed(request, *args, **kwargs):
        if getattr(settings, "COMMUNITY_ALLOW_LEGACY_CONTENT_API", False):
            return legacy_view(request, *args, **kwargs)
        require_moderator(request.user)
        if request.method != "GET":
            return JsonResponse(
                {
                    "code": "community_service_moved",
                    "detail": "Open the current Community moderation workspace.",
                },
                status=409,
            )
        raw = getattr(settings, "COMMUNITY_STAFF_ORIGIN", "")
        host = urlsplit(f"//{request.get_host()}").hostname
        for candidate in getattr(settings, "COMMUNITY_STAFF_ALLOWED_ORIGINS", []):
            if urlsplit(candidate).hostname == host:
                raw = candidate
                break
        url = urlsplit(raw)
        local = getattr(settings, "LOCAL_DEVELOPMENT", False)
        if (
            url.username
            or url.password
            or url.query
            or url.fragment
            or url.path not in {"", "/"}
            or not url.hostname
            or (
                url.scheme != "https"
                and not (
                    local and url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost"}
                )
            )
        ):
            return JsonResponse(
                {
                    "code": "community_unavailable",
                    "detail": "Community moderation is not configured.",
                },
                status=503,
            )
        queue = "?queue=reports" if reports else ""
        return HttpResponseRedirect(f"{raw.rstrip('/')}/staff/{queue}")

    return routed
