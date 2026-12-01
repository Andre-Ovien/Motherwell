from django.urls import path

from .views import CurrentPolicyView, ResourceDetailView, ResourceListView

app_name = "support_resources"
urlpatterns = [
    path("", ResourceListView.as_view(), name="list"),
    path("policy/", CurrentPolicyView.as_view(), name="policy"),
    path("<uuid:pk>/", ResourceDetailView.as_view(), name="detail"),
]
