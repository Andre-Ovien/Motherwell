from django.urls import path

from . import care

urlpatterns = [
    path(
        "members/<uuid:member_id>/follow-up/", care.member_follow_up, name="care_member_follow_up"
    ),
    path("check-ins/", care.checkins, name="care_checkins"),
    path("check-ins/<uuid:pk>/", care.checkin, name="care_checkin"),
    path("concerns/", care.concerns, name="care_concerns"),
    path("concerns/<uuid:pk>/", care.concern, name="care_concern"),
    path("conversations/", care.conversations, name="care_conversations"),
    path("conversations/<uuid:pk>/", care.conversation, name="care_conversation"),
]
