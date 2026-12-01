from django.urls import path

from . import moderation
from .audio_host import audio_host_api, group_video_host_api
from .community_service import community_content_view

urlpatterns = [
    path(
        "reports/",
        community_content_view(moderation.reports, reports=True),
        name="moderation_reports",
    ),
    path(
        "reports/<uuid:pk>/",
        community_content_view(moderation.report_detail, reports=True),
        name="moderation_report",
    ),
    path("posts/", community_content_view(moderation.posts), name="moderation_posts"),
    path(
        "posts/<uuid:pk>/", community_content_view(moderation.post_detail), name="moderation_post"
    ),
    path(
        "comments/<uuid:pk>/",
        community_content_view(moderation.comment_detail),
        name="moderation_comment",
    ),
    path("members/<uuid:member_id>/", moderation.member_detail, name="moderation_member"),
    path(
        "history/<str:target_type>/<uuid:pk>/",
        community_content_view(moderation.content_history),
        name="moderation_history",
    ),
    path("sessions/", moderation.sessions, name="moderation_sessions"),
    path("sessions/new/", moderation.session_create, name="moderation_session_create"),
    path("sessions/<uuid:pk>/", moderation.session_detail, name="moderation_session"),
    path("sessions/<uuid:pk>/audio/", audio_host_api, name="audio_host"),
    path("sessions/<uuid:pk>/group-video/", group_video_host_api, name="group_video_host"),
    path("sessions/<uuid:pk>/edit/", moderation.session_edit, name="moderation_session_edit"),
    path(
        "sessions/<uuid:pk>/history/", moderation.session_history, name="moderation_session_history"
    ),
    path(
        "sessions/<uuid:pk>/registrations/",
        moderation.registrations,
        name="moderation_registrations",
    ),
    path(
        "sessions/<uuid:pk>/registrations/<uuid:registration_id>/",
        moderation.registration_detail,
        name="moderation_registration",
    ),
    path("sessions/<uuid:pk>/video/", moderation.video_roster, name="moderation_video"),
    path(
        "sessions/<uuid:pk>/video/<uuid:admission_id>/",
        moderation.video_admission,
        name="moderation_video_admission",
    ),
]
