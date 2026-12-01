from django.urls import path

from . import views
from .daily_mood_api import (
    MemberDailyMoodHistory,
    MemberDailyMoodToday,
    StaffDailyMoodHistory,
    StaffDailyMoodToday,
)
from .trends import MemberTrendsView, StaffMemberTrendsView

app_name = "wellness"

urlpatterns = [
    path("daily-mood/today/", MemberDailyMoodToday.as_view(), name="daily-mood-today"),
    path("daily-mood/", MemberDailyMoodHistory.as_view(), name="daily-mood-history"),
    path(
        "staff/members/<uuid:member_id>/daily-mood/today/",
        StaffDailyMoodToday.as_view(),
        name="staff-daily-mood-today",
    ),
    path(
        "staff/members/<uuid:member_id>/daily-mood/",
        StaffDailyMoodHistory.as_view(),
        name="staff-daily-mood-history",
    ),
    path("trends/", MemberTrendsView.as_view(), name="trends"),
    path(
        "staff/members/<uuid:member_id>/trends/",
        StaffMemberTrendsView.as_view(),
        name="staff-member-trends",
    ),
    path("template/", views.CurrentTemplateView.as_view(), name="template"),
    path("check-ins/", views.CheckInListCreateView.as_view(), name="checkins"),
    path("check-ins/<uuid:pk>/", views.CheckInDetailView.as_view(), name="detail"),
    path("staff/", views.StaffCheckInListView.as_view(), name="staff-list"),
    path("staff/<uuid:pk>/", views.StaffCheckInDetailView.as_view(), name="staff-detail"),
    path("staff/<uuid:pk>/review/", views.StaffReviewView.as_view(), name="review"),
    path("staff/<uuid:pk>/history/", views.StaffReviewHistoryView.as_view(), name="history"),
]
