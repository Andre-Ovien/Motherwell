from django.urls import path

from accounts.authentication import BearerAuthentication
from core.permissions import IsMember

from . import api_views as views


def member(view):
    return view.as_view(
        authentication_classes=[BearerAuthentication], permission_classes=[IsMember]
    )


urlpatterns = [
    path("incoming/", member(views.Incoming)),
    path("devices/", member(views.Device)),
    path("offers/<uuid:call_id>/", member(views.MemberCall)),
    path("space-replays/", member(views.ReplayList)),
    path("space-replays/<uuid:session_id>/play/", member(views.Play), name="space-replay-play"),
]
