from django.urls import path

from . import administration as views

urlpatterns = [
    path("accounts/", views.accounts, name="admin_accounts"),
    path("accounts/invite/", views.invite, name="admin_invite"),
    path("accounts/<uuid:pk>/", views.account, name="admin_account"),
    path(
        "accounts/<uuid:pk>/assignment/",
        views.account_action,
        {"kind": "assignment"},
        name="admin_assignment",
    ),
    path(
        "accounts/<uuid:pk>/moderator/",
        views.account_action,
        {"kind": "moderator"},
        name="admin_moderator",
    ),
    path("accounts/<uuid:pk>/setup/", views.account_action, {"kind": "setup"}, name="admin_setup"),
    path("activity/", views.activity, name="admin_activity"),
    path("privacy/", views.privacy_requests, name="admin_privacy_requests"),
    path("privacy/<uuid:pk>/", views.privacy_request, name="admin_privacy_request"),
]
