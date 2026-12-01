from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from accounts.password_reset_web import reset_password
from accounts.privacy_web import request_account_deletion
from core.internal_community import CommunityBridgeView
from core.internal_messaging import MessagesAuthorizationView, RouteCareRequestView
from core.views import LivenessView, ReadinessView

urlpatterns = [
    path("reset-password", reset_password, name="member_password_reset"),
    path("account-deletion/request/", request_account_deletion, name="member_account_deletion"),
    path("staff/", include("staff_dashboard.urls")),
    path("health/live/", LivenessView.as_view()),
    path("health/ready/", ReadinessView.as_view()),
    path("api/v1/schema/", SpectacularAPIView.as_view()),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/internal/community/", CommunityBridgeView.as_view(), name="internal_community"),
    path(
        "api/v1/internal/messaging/route-care/",
        RouteCareRequestView.as_view(),
        name="internal_messaging_route_care",
    ),
    path(
        "api/v1/internal/messaging/authorize/",
        MessagesAuthorizationView.as_view(),
        name="internal_messaging_authorize",
    ),
    path("api/v1/enrollment/", include("enrollment.urls")),
    path("api/v1/messaging/", include("messaging.urls")),
    path("api/v1/wellness/", include("wellness.urls")),
    path("api/v1/crisis/resources/", include("support_resources.urls")),
    path("api/v1/crisis/concerns/", include("crisis.urls")),
    path("api/v1/community/", include("community.urls")),
    path("api/v1/community/sessions/", include("community_sessions.urls")),
    path("api/v1/calling/", include("care_continuity.urls")),
    path("api/v1/video/", include("video.urls")),
    path("api/v1/program/", include("programs.urls")),
    path("api/v1/notifications/", include("notifications.urls")),
]
