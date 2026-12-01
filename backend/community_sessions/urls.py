from django.urls import path

from . import views

app_name = "community_sessions"
urlpatterns = [
    path("", views.MemberSessionListView.as_view(), name="list"),
    path("revision/", views.MemberSessionRevisionView.as_view(), name="revision"),
    path("staff/", views.StaffSessionListCreateView.as_view(), name="staff-list"),
    path("staff/<uuid:pk>/", views.StaffSessionDetailView.as_view(), name="staff-detail"),
    path("staff/<uuid:pk>/actions/", views.StaffSessionActionView.as_view(), name="staff-action"),
    path("staff/<uuid:pk>/history/", views.StaffSessionHistoryView.as_view(), name="staff-history"),
    path(
        "staff/<uuid:pk>/registrations/",
        views.StaffRegistrationListView.as_view(),
        name="staff-registrations",
    ),
    path(
        "staff/<uuid:pk>/registrations/<uuid:registration_id>/actions/",
        views.StaffRegistrationActionView.as_view(),
        name="staff-registration-action",
    ),
    path(
        "staff/<uuid:pk>/registrations/<uuid:registration_id>/history/",
        views.StaffRegistrationHistoryView.as_view(),
        name="staff-registration-history",
    ),
    path("<uuid:pk>/", views.MemberSessionDetailView.as_view(), name="detail"),
    path("<uuid:pk>/registration/", views.MemberRegistrationView.as_view(), name="registration"),
]
