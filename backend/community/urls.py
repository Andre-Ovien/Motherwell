from django.urls import path

from . import views

app_name = "community"
urlpatterns = [
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("participation/", views.ParticipationView.as_view(), name="participation"),
    path("guidelines/", views.GuidelinesView.as_view(), name="guidelines"),
    path("guidelines/accept/", views.AcceptGuidelinesView.as_view(), name="accept-guidelines"),
    path("members/", views.MemberDirectoryView.as_view(), name="members"),
    path("posts/", views.PostListView.as_view(), name="posts"),
    path("posts/<uuid:pk>/", views.PostDetailView.as_view(), name="post-detail"),
    path("posts/<uuid:post_id>/comments/", views.CommentListView.as_view(), name="comments"),
    path("blocks/", views.BlockListView.as_view(), name="blocks"),
    path("blocks/<uuid:blocked_user_id>/", views.OwnBlockDetailView.as_view(), name="block-detail"),
    path("reports/", views.ReportListView.as_view(), name="reports"),
    path("reports/<uuid:pk>/", views.ReportDetailView.as_view(), name="report-detail"),
    path("moderation/posts/", views.ModeratorPostListView.as_view(), name="moderation-posts"),
    path(
        "moderation/posts/<uuid:pk>/",
        views.ModeratorPostDetailView.as_view(),
        name="moderation-post-detail",
    ),
    path(
        "moderation/posts/<uuid:post_id>/comments/",
        views.ModeratorCommentListView.as_view(),
        name="moderation-comments",
    ),
    path("moderation/reports/", views.ModeratorReportListView.as_view(), name="moderation-reports"),
    path(
        "moderation/reports/<uuid:pk>/",
        views.ModeratorReportDetailView.as_view(),
        name="moderation-report-detail",
    ),
    path(
        "moderation/reports/<uuid:pk>/actions/",
        views.ModerateReportView.as_view(),
        name="moderate-report",
    ),
    path(
        "moderation/content/<str:target_type>/<uuid:pk>/",
        views.ModerateContentView.as_view(),
        name="moderate-content",
    ),
    path(
        "moderation/members/<uuid:member_id>/",
        views.RestrictMemberView.as_view(),
        name="restrict-member",
    ),
    path(
        "moderation/history/<str:target_type>/<uuid:pk>/",
        views.ModeratorHistoryView.as_view(),
        name="moderation-history",
    ),
]
