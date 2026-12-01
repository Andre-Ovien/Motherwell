from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import SupportResource
from .serializers import (
    LocationQuerySerializer,
    PublicationSerializer,
    ResourcePageSerializer,
    ResourceSerializer,
)

LOCATION_PARAMETERS = [
    OpenApiParameter(name="country", type=str, required=True, enum=["US"]),
    OpenApiParameter(name="region", type=str),
    OpenApiParameter(name="locality", type=str),
    OpenApiParameter(name="postal_code", type=str),
]


class PublicResourcesMixin:
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []  # Immediate-help access must not depend on Redis/auth.

    def location(self):
        allowed = {
            key: value
            for key, value in self.request.query_params.items()
            if key not in {"cursor", "page_size", "format"}
        }
        serializer = LocationQuerySerializer(data=allowed)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class ResourceListView(PublicResourcesMixin, generics.ListAPIView):
    serializer_class = ResourceSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SupportResource.objects.none()
        location = self.location()
        self.publication = services.current_publication(location["country"])
        query = SupportResource.objects.filter(publication=self.publication)
        query = query.filter(Q(region="") | Q(region=location.get("region", "")))
        query = query.filter(Q(locality="") | Q(locality=location.get("locality", "")))
        query = query.filter(Q(postal_code="") | Q(postal_code=location.get("postal_code", "")))
        return query

    @extend_schema(parameters=LOCATION_PARAMETERS, responses=ResourcePageSerializer, auth=[])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["publication"] = PublicationSerializer(self.publication).data
        return response


class ResourceDetailView(PublicResourcesMixin, generics.RetrieveAPIView):
    serializer_class = ResourceSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SupportResource.objects.none()
        location = self.location()
        publication = services.current_publication(location["country"])
        return SupportResource.objects.filter(publication=publication)

    @extend_schema(parameters=LOCATION_PARAMETERS[:1], auth=[])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CurrentPolicyView(PublicResourcesMixin, APIView):
    @extend_schema(parameters=LOCATION_PARAMETERS[:1], responses=PublicationSerializer, auth=[])
    def get(self, request):
        location = self.location()
        return Response(
            PublicationSerializer(services.current_publication(location["country"])).data
        )
