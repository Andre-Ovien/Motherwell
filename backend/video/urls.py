from django.urls import path

from . import views
from .call_views import MemberCalls

app_name = "video"
urlpatterns = [
    path("care/<uuid:conversation>/<slug:device>/", MemberCalls.as_view(), name="care-calls"),
    path("capabilities/", views.CapabilitiesView.as_view(), name="capabilities"),
    path("sessions/<uuid:session_id>/room/", views.RoomView.as_view(), name="room"),
    path(
        "sessions/<uuid:session_id>/provision/", views.ProvisionRoomView.as_view(), name="provision"
    ),
    path(
        "sessions/<uuid:session_id>/admissions/",
        views.RequestAdmissionView.as_view(),
        name="request-admission",
    ),
    path("sessions/<uuid:session_id>/roster/", views.HostRosterView.as_view(), name="roster"),
    path(
        "sessions/<uuid:session_id>/participants/",
        views.ActiveParticipantsView.as_view(),
        name="participants",
    ),
    path("admissions/<uuid:pk>/", views.OwnAdmissionView.as_view(), name="admission"),
    path("admissions/<uuid:pk>/credentials/", views.CredentialsView.as_view(), name="credentials"),
    path("admissions/<uuid:pk>/leave/", views.LeaveAdmissionView.as_view(), name="leave"),
    path("admissions/<uuid:pk>/actions/", views.HostActionView.as_view(), name="host-action"),
    path(
        "admissions/<uuid:pk>/speaker-request/",
        views.SpeakerRequestView.as_view(),
        name="speaker-request",
    ),
    path("webhooks/livekit/", views.LiveKitWebhookView.as_view(), name="webhook"),
]
