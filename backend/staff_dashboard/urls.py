from django.urls import include, path

from video.call_views import staff_calls

from . import auth, care_requests, care_transcript, messaging, notifications, password_setup, views

app_name = "staff_dashboard"

urlpatterns = [
    path("messaging/<uuid:member_id>/photo/", messaging.member_photo, name="messages_member_photo"),
    path("calling/", include("care_continuity.staff_urls")),
    path("messaging/<uuid:member_id>/calls/<uuid:conversation>/", staff_calls, name="care_calls"),
    path("", views.home, name="home"),
    path("notifications/care-requests/", care_requests.poll, name="care_requests_poll"),
    path("notifications/", notifications.inbox, name="notifications"),
    path(
        "messaging/<uuid:member_id>/care-history/",
        care_transcript.history,
        name="messages_care_history",
    ),
    path("messaging/<uuid:member_id>/mood/", messaging.member_mood, name="messages_member_mood"),
    path(
        "messaging/<uuid:member_id>/member-devices/",
        messaging.member_devices,
        name="messages_member_devices",
    ),
    path(
        "messaging/<uuid:member_id>/device-access/",
        messaging.device_access,
        name="messages_device_access",
    ),
    path("messaging/<uuid:member_id>/bootstrap/", messaging.bootstrap, name="messages_bootstrap"),
    path(
        "messaging/<uuid:member_id>/relay/<path:relay_path>",
        messaging.proxy,
        name="messages_proxy",
    ),
    path("login/", auth.login, name="login"),
    path("mfa/", auth.mfa, name="mfa"),
    path("logout/", auth.logout, name="logout"),
    path("set-password/", password_setup.password_setup, name="password_setup"),
    path("enrollments/", include("staff_dashboard.urls_enrollment")),
    path("care/", include("staff_dashboard.urls_care")),
    path("moderation/", include("staff_dashboard.urls_moderation")),
    path("program/", include("staff_dashboard.urls_programs")),
    path("administration/", include("staff_dashboard.urls_administration")),
]
