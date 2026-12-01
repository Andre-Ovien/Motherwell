from django.urls import path

from messaging import views

app_name = "messaging"

urlpatterns = [
    path(
        "staff/follow-up-requests/",
        views.MemberFollowUpCreateView.as_view(),
        name="member-follow-up",
    ),
    path("conversations/", views.ConversationListCreateView.as_view(), name="conversation-list"),
    path(
        "conversations/<uuid:pk>/",
        views.ConversationDetailView.as_view(),
        name="conversation-detail",
    ),
    path(
        "conversations/<uuid:conversation_id>/messages/",
        views.MessageListCreateView.as_view(),
        name="message-list",
    ),
    path(
        "conversations/<uuid:pk>/transition/",
        views.ConversationTransitionView.as_view(),
        name="conversation-transition",
    ),
]
