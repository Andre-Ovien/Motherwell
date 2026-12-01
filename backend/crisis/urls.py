from django.urls import path

from . import views

app_name = "crisis"

urlpatterns = [
    path("", views.MemberConcernListCreateView.as_view(), name="member-list"),
    path("staff/", views.StaffConcernListView.as_view(), name="staff-list"),
    path("staff/<uuid:pk>/", views.StaffConcernDetailView.as_view(), name="staff-detail"),
    path("staff/<uuid:pk>/actions/", views.StaffConcernActionView.as_view(), name="staff-action"),
    path("staff/<uuid:pk>/events/", views.StaffConcernEventsView.as_view(), name="staff-events"),
    path("<uuid:pk>/", views.MemberConcernDetailView.as_view(), name="member-detail"),
]
