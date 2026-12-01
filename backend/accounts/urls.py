from django.urls import path

from accounts import privacy_views, views
from accounts.messaging_attestations import CareDeviceView, MemberMessagingDeviceView
from accounts.profile_photos import MyProfilePhotoView

app_name = "accounts"

urlpatterns = [
    path("me/photo/", MyProfilePhotoView.as_view(), name="my_profile_photo"),
    path(
        "messaging-device/care-team/<uuid:staff_id>/", CareDeviceView.as_view(), name="care-device"
    ),
    path("messaging-device/", MemberMessagingDeviceView.as_view(), name="messaging-device"),
    path("closure-requests/", privacy_views.ClosureRequestListView.as_view(), name="closure-list"),
    path(
        "closure-requests/<uuid:pk>/",
        privacy_views.ClosureRequestDetailView.as_view(),
        name="closure-detail",
    ),
    path(
        "staff/closure-requests/",
        privacy_views.StaffClosureListView.as_view(),
        name="staff-closure-list",
    ),
    path(
        "staff/closure-requests/<uuid:pk>/",
        privacy_views.StaffClosureDetailView.as_view(),
        name="staff-closure-detail",
    ),
    path(
        "staff/closure-requests/<uuid:pk>/history/",
        privacy_views.StaffClosureHistoryView.as_view(),
        name="staff-closure-history",
    ),
    path(
        "staff/closure-requests/<uuid:pk>/actions/",
        privacy_views.StaffClosureActionView.as_view(),
        name="staff-closure-action",
    ),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("refresh/", views.RefreshView.as_view(), name="refresh"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("me/", views.MeView.as_view(), name="me"),
    path("verify-email/", views.VerifyEmailView.as_view(), name="verify-email"),
    path(
        "verification-resend/", views.VerificationResendView.as_view(), name="verification-resend"
    ),
    path(
        "password-reset-request/",
        views.PasswordResetRequestView.as_view(),
        name="password-reset-request",
    ),
    path(
        "password-reset-confirm/",
        views.PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path("mfa/verify/", views.MFAVerifyView.as_view(), name="mfa-verify"),
]
