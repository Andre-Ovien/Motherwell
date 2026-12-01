from django.urls import path

from . import views

urlpatterns = [
    path("devices/", views.DevicesView.as_view()),
    path("devices/<uuid:device_id>/", views.UnregisterDeviceView.as_view()),
    path("preferences/", views.PreferencesView.as_view()),
    path("inbox/", views.InboxView.as_view()),
    path("inbox/<uuid:notification_id>/", views.InboxDetailView.as_view()),
    path("inbox/<uuid:notification_id>/read/", views.ReadNotificationView.as_view()),
    path("unread-count/", views.UnreadCountView.as_view()),
]
