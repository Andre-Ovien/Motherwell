from django.urls import path

from . import views
from .views_participation import ParticipationView, StaffParticipationView

app_name = "programs"
urlpatterns = [
    path("", views.MyProgramView.as_view(), name="summary"),
    path("participation/", ParticipationView.as_view(), name="participation"),
    path(
        "staff/members/<uuid:member_id>/participation/",
        StaffParticipationView.as_view(),
        name="staff-participation",
    ),
    path("publication/", views.CurrentPublicationView.as_view(), name="publication"),
    path("announcements/", views.AnnouncementListView.as_view(), name="announcements"),
    path("announcements/<uuid:pk>/", views.AnnouncementDetailView.as_view(), name="announcement"),
    path(
        "staff/publications/", views.StaffPublicationListView.as_view(), name="staff-publications"
    ),
    path(
        "staff/publications/<uuid:pk>/",
        views.StaffPublicationDetailView.as_view(),
        name="staff-publication",
    ),
    path(
        "staff/publications/<uuid:pk>/actions/",
        views.StaffPublicationActionView.as_view(),
        name="staff-publication-action",
    ),
    path(
        "staff/publications/<uuid:pk>/history/",
        views.StaffPublicationHistoryView.as_view(),
        name="staff-publication-history",
    ),
    path(
        "staff/announcements/",
        views.StaffAnnouncementListView.as_view(),
        name="staff-announcements",
    ),
    path(
        "staff/announcements/<uuid:pk>/",
        views.StaffAnnouncementDetailView.as_view(),
        name="staff-announcement",
    ),
    path(
        "staff/announcements/<uuid:pk>/actions/",
        views.StaffAnnouncementActionView.as_view(),
        name="staff-announcement-action",
    ),
    path(
        "staff/announcements/<uuid:pk>/history/",
        views.StaffAnnouncementHistoryView.as_view(),
        name="staff-announcement-history",
    ),
]
