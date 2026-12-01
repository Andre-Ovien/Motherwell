from django.urls import path

from . import views

app_name = "enrollment"

urlpatterns = [
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("consent-documents/", views.ConsentDocumentListView.as_view(), name="consent-documents"),
    path(
        "consent-documents/<uuid:pk>/",
        views.ConsentDocumentDetailView.as_view(),
        name="consent-document",
    ),
    path("questionnaire/", views.CurrentQuestionnaireView.as_view(), name="questionnaire"),
    path("consent-receipts/", views.ConsentReceiptListView.as_view(), name="consent-receipts"),
    path("me/", views.MyEnrollmentView.as_view(), name="me"),
    path("submit/", views.SubmitEnrollmentView.as_view(), name="submit"),
    path("history/", views.EnrollmentHistoryListView.as_view(), name="history"),
    path("staff/", views.StaffEnrollmentListView.as_view(), name="staff-list"),
    path("staff/<uuid:pk>/", views.StaffEnrollmentDetailView.as_view(), name="staff-detail"),
    path(
        "staff/<uuid:pk>/transition/",
        views.StaffEnrollmentTransitionView.as_view(),
        name="staff-transition",
    ),
    path(
        "staff/<uuid:pk>/consent-receipts/",
        views.StaffConsentReceiptListView.as_view(),
        name="staff-consent-receipts",
    ),
    path(
        "staff/<uuid:pk>/history/",
        views.StaffEnrollmentHistoryListView.as_view(),
        name="staff-history",
    ),
]
