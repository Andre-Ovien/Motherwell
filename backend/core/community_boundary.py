"""Close legacy public Community APIs after the Node service cutover.

Historical test fixtures can opt in to old routes. Account policy services and
the independently scoped Spaces session APIs remain available internally.
"""

from django.conf import settings
from django.http import JsonResponse


class CommunityContentBoundaryMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path.startswith("/api/v1/community/")
            and not request.path.startswith("/api/v1/community/sessions/")
            and not getattr(settings, "COMMUNITY_ALLOW_LEGACY_CONTENT_API", False)
        ):
            return JsonResponse(
                {
                    "code": "community_service_moved",
                    "detail": "Use the current application to access Community.",
                },
                status=410,
            )
        return self.get_response(request)
