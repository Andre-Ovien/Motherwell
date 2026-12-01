from django.urls import path

from . import enrollment

urlpatterns = [
    path("", enrollment.enrollment_list, name="enrollment_list"),
    path("<uuid:pk>/", enrollment.enrollment_detail, name="enrollment_detail"),
    path("<uuid:pk>/consents/", enrollment.enrollment_consents, name="enrollment_consents"),
    path("<uuid:pk>/history/", enrollment.enrollment_history, name="enrollment_history"),
    path(
        "<uuid:pk>/participation/",
        enrollment.enrollment_participation,
        name="enrollment_participation",
    ),
]
